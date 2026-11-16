"""
LangGraph orchestration for the Customer Engagement Assistant.

Graph nodes:
  classify → strategy → retrieve_offers → generate → safety → END

The LLM (Amazon Nova Pro) is used ONLY for message generation (FR-04).
Classification, strategy, offer lookup, and safety checks are deterministic.
"""
from __future__ import annotations
import json
from typing import TypedDict, Any
from langgraph.graph import StateGraph, END
from langchain_aws import ChatBedrockConverse
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from app import config
from app.classifier import classify
from app.guardrails import (
    validate_offer, best_offer_for_segment,
    billing_reminder_config, safety_check, required_disclaimer,
)
from app.vector_store import search
from app.policy import SEGMENT_RULES, REMINDER_STAGES


# ── LLM (Amazon Nova Pro — best on Bedrock) ───────────────────────────────────
llm = ChatBedrockConverse(
    model=config.CHAT_MODEL,
    region_name=config.AWS_REGION,
    temperature=0.3,
    max_tokens=1024,
)

# ── State ─────────────────────────────────────────────────────────────────────
class CEAState(TypedDict, total=False):
    profile: dict[str, Any]
    classification: dict
    strategy: dict
    offer: dict | None
    offer_validation: dict
    campaign_context: list[dict]   # RAG chunks from ChromaDB
    subject: str
    body: str
    safety: dict
    status: str                    # draft | blocked | approved | rejected
    block_reason: str


# ── Node: classify ────────────────────────────────────────────────────────────
def node_classify(state: CEAState) -> dict:
    result = classify(state["profile"])
    return {"classification": result}


# ── Node: strategy ────────────────────────────────────────────────────────────
def node_strategy(state: CEAState) -> dict:
    primary = state["classification"]["primary_segment"]
    rule = SEGMENT_RULES.get(primary, {})
    strategy = {
        "segment": primary,
        "objective": rule.get("objective", "general"),
        "tone": rule.get("tone", "professional"),
        "description": rule.get("description", ""),
    }
    if primary == "payment_reminder":
        overdue = state["profile"].get("overdue_days", 0)
        cfg = billing_reminder_config(overdue)
        strategy["reminder_stage"] = cfg["stage"]
        strategy["reminder_label"] = cfg["label"]
        strategy["support_link"] = cfg["support_link"]
    return {"strategy": strategy}


# ── Node: retrieve campaign context via ChromaDB ──────────────────────────────
def node_retrieve(state: CEAState) -> dict:
    segment = state["classification"]["primary_segment"]
    query = f"approved offers rewards campaigns for segment {segment}"
    chunks = search(query, top_k=config.TOP_K)
    # Also find best pre-approved offer
    offer = best_offer_for_segment(segment)
    validation = {"valid": True, "reason": "No offer needed"} if not offer else \
        validate_offer(offer["offer_id"], segment, state["profile"])
    return {"campaign_context": chunks, "offer": offer, "offer_validation": validation}


# ── Node: generate email draft ────────────────────────────────────────────────
_TONE_GUIDE = {
    "warm_appreciative": "warm, deeply appreciative, personal",
    "friendly_professional": "friendly yet professional",
    "helpful_concerned": "helpful, gently concerned, re-engaging",
    "gentle_winback": "gentle, inviting, non-pushy",
    "courteous_reminder": "polite, courteous, non-threatening",
    "firm_reminder": "firm but respectful, clear urgency",
    "urgent_notice": "serious, urgent, fact-based, still respectful",
}

SYSTEM_PROMPT = """\
You are a customer communication assistant for a retail/telecom company.
Your task: draft a personalised email (subject + body) for the customer.

RULES (non-negotiable):
1. Use ONLY the customer facts and campaign data provided — never invent amounts, dates, or offers.
2. Apply the tone exactly as instructed.
3. Include the required disclaimer verbatim at the end of the email body.
4. Never use prohibited language or make unsupported promises.
5. Keep the body concise (≤ 200 words).
6. Output ONLY valid JSON: {{"subject": "...", "body": "..."}}.

CUSTOMER PROFILE:
{profile}

SEGMENT: {segment}
OBJECTIVE: {objective}
TONE: {tone_guide}

APPROVED OFFER (if applicable):
{offer_json}

CAMPAIGN CONTEXT (verified data only):
{context}

REQUIRED DISCLAIMER (append verbatim to body):
{disclaimer}
"""

def node_generate(state: CEAState) -> dict:
    profile = state["profile"]
    strategy = state["strategy"]
    offer = state["offer"]
    chunks = state["campaign_context"]
    segment = strategy["segment"]

    tone_key = strategy.get("tone", "friendly_professional")
    tone_guide = _TONE_GUIDE.get(tone_key, tone_key)

    offer_json = json.dumps(offer, indent=2) if offer and state["offer_validation"]["valid"] else "No offer applicable"
    context = "\n---\n".join(c["text"] for c in chunks) if chunks else "No additional campaign data available."
    disclaimer = required_disclaimer(segment)

    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM_PROMPT),
        ("human", "Generate the email now."),
    ])
    chain = prompt | llm | StrOutputParser()

    raw = chain.invoke({
        "profile": json.dumps(profile, indent=2),
        "segment": segment,
        "objective": strategy.get("objective", ""),
        "tone_guide": tone_guide,
        "offer_json": offer_json,
        "context": context,
        "disclaimer": disclaimer,
    })

    # Parse JSON safely
    try:
        # Strip markdown code fences if present
        clean = raw.strip()
        if clean.startswith("```"):
            clean = "\n".join(clean.split("\n")[1:])
            if clean.endswith("```"):
                clean = clean[:-3]
        parsed = json.loads(clean)
        subject = parsed.get("subject", "Message from us")
        body = parsed.get("body", raw)
    except Exception:
        subject = "Important message from us"
        body = raw

    return {"subject": subject, "body": body}


# ── Node: safety check ────────────────────────────────────────────────────────
def node_safety(state: CEAState) -> dict:
    full_text = f"{state.get('subject', '')} {state.get('body', '')}"
    result = safety_check(
        full_text,
        state["profile"],
        state["classification"]["primary_segment"],
        email_count_30d=state["profile"].get("emails_sent_30d", 0),
    )
    if result["passed"]:
        return {"safety": result, "status": "draft"}
    return {
        "safety": result,
        "status": "blocked",
        "block_reason": "; ".join(result["issues"]),
    }


# ── Conditional routing ───────────────────────────────────────────────────────
def route_consent(state: CEAState):
    if not state["classification"].get("has_consent", True):
        return "blocked_consent"
    return "strategy"


def route_after_safety(state: CEAState):
    return "blocked" if state.get("status") == "blocked" else "done"


def node_blocked_consent(state: CEAState) -> dict:
    return {
        "status": "blocked",
        "block_reason": "Customer has not given email marketing consent.",
        "subject": "",
        "body": "",
    }


def node_blocked(state: CEAState) -> dict:
    return {"status": "blocked"}


def node_done(state: CEAState) -> dict:
    return {"status": "draft"}


# ── Build graph ───────────────────────────────────────────────────────────────
builder = StateGraph(CEAState)
builder.add_node("classify", node_classify)
builder.add_node("consent_gate", lambda s: s)        # pass-through for routing
builder.add_node("blocked_consent", node_blocked_consent)
builder.add_node("strategy", node_strategy)
builder.add_node("retrieve", node_retrieve)
builder.add_node("generate", node_generate)
builder.add_node("safety", node_safety)
builder.add_node("blocked", node_blocked)
builder.add_node("done", node_done)

builder.set_entry_point("classify")
builder.add_edge("classify", "consent_gate")
builder.add_conditional_edges(
    "consent_gate", route_consent,
    {"blocked_consent": "blocked_consent", "strategy": "strategy"},
)
builder.add_edge("blocked_consent", END)
builder.add_edge("strategy", "retrieve")
builder.add_edge("retrieve", "generate")
builder.add_edge("generate", "safety")
builder.add_conditional_edges(
    "safety", route_after_safety,
    {"blocked": "blocked", "done": "done"},
)
builder.add_edge("blocked", END)
builder.add_edge("done", END)

cea_graph = builder.compile()


# ── Public entry point ─────────────────────────────────────────────────────────
def run_pipeline(profile: dict) -> dict:
    """Run the full CEA pipeline and return the state dict."""
    return cea_graph.invoke({"profile": profile})
