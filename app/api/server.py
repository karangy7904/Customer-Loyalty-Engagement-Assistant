"""
FastAPI REST API — exposes CEA pipeline as HTTP endpoints (FR-08, FR-10).
"""
from __future__ import annotations
import uuid
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Any
from app.agent.graph import run_pipeline
from app import audit
from app.mailer import send as mock_send
from app.vector_store import index_chunks

app = FastAPI(title="Customer Engagement Assistant", version="1.0.0")

# In-memory draft store (use a DB for production)
_drafts: dict[str, dict] = {}


# ── Schemas ───────────────────────────────────────────────────────────────────

class CustomerProfile(BaseModel):
    customer_id: str
    name: str
    email: str
    tenure_months: int = 0
    payment_consistency_pct: float = 100.0
    activity_score: float = 50.0
    activity_trend_pct: float = 0.0
    days_inactive: int = 0
    overdue_days: int = 0
    emails_sent_30d: int = 0
    email_consent: bool = True
    plan: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class ReviewAction(BaseModel):
    draft_id: str
    action: str           # approved | rejected | edited
    reviewer_note: str = ""
    edited_subject: str | None = None
    edited_body: str | None = None


class SendRequest(BaseModel):
    draft_id: str


class CampaignChunk(BaseModel):
    chunk_id: str
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "Customer Engagement Assistant"}


@app.post("/generate")
def generate_draft(profile: CustomerProfile):
    """
    Accept a customer profile, run the full pipeline, return a reviewable draft.
    """
    result = run_pipeline(profile.model_dump())
    draft_id = str(uuid.uuid4())[:8]

    draft = {
        "draft_id": draft_id,
        "profile": profile.model_dump(),
        "classification": result.get("classification", {}),
        "strategy": result.get("strategy", {}),
        "offer": result.get("offer"),
        "offer_validation": result.get("offer_validation", {}),
        "subject": result.get("subject", ""),
        "body": result.get("body", ""),
        "safety": result.get("safety", {}),
        "status": result.get("status", "blocked"),
        "block_reason": result.get("block_reason", ""),
    }

    _drafts[draft_id] = draft

    # Audit
    audit.log_draft(
        profile=profile.model_dump(),
        classification=draft["classification"],
        strategy=draft["strategy"],
        offer=draft["offer"],
        subject=draft["subject"],
        body=draft["body"],
        safety=draft["safety"],
        status=draft["status"],
        draft_id=draft_id,
    )

    return draft


@app.get("/draft/{draft_id}")
def get_draft(draft_id: str):
    if draft_id not in _drafts:
        raise HTTPException(404, f"Draft {draft_id} not found")
    return _drafts[draft_id]


@app.post("/review")
def review_draft(action: ReviewAction):
    """
    Human review — approve, reject, or edit a draft (FR-08).
    """
    if action.draft_id not in _drafts:
        raise HTTPException(404, f"Draft {action.draft_id} not found")

    if action.action not in ("approved", "rejected", "edited"):
        raise HTTPException(400, "action must be approved | rejected | edited")

    draft = _drafts[action.draft_id]

    if action.action == "edited":
        if action.edited_subject:
            draft["subject"] = action.edited_subject
        if action.edited_body:
            draft["body"] = action.edited_body
        draft["status"] = "approved"
    elif action.action == "approved":
        draft["status"] = "approved"
    else:
        draft["status"] = "rejected"

    audit.log_review(
        draft_id=action.draft_id,
        action=action.action,
        reviewer_note=action.reviewer_note,
        edited_body=action.edited_body,
    )
    return {"draft_id": action.draft_id, "status": draft["status"]}


@app.post("/send")
def send_email(req: SendRequest):
    """
    Controlled delivery — only sends if approved + safety passed (FR-10).
    """
    if req.draft_id not in _drafts:
        raise HTTPException(404, f"Draft {req.draft_id} not found")
    draft = _drafts[req.draft_id]
    result = mock_send(
        draft_id=req.draft_id,
        to_email=draft["profile"]["email"],
        subject=draft["subject"],
        body=draft["body"],
        status=draft["status"],
        safety_passed=draft["safety"].get("passed", False),
    )
    return result


@app.post("/campaigns/index")
def index_campaign_data(chunks: list[CampaignChunk]):
    """Index campaign/offer data into ChromaDB for RAG retrieval."""
    rows = [{"chunk_id": c.chunk_id, "text": c.text, "metadata": c.metadata} for c in chunks]
    index_chunks(rows)
    return {"indexed": len(rows)}


@app.get("/drafts")
def list_drafts():
    return [
        {
            "draft_id": k,
            "customer_id": v["profile"].get("customer_id"),
            "name": v["profile"].get("name"),
            "segment": v["classification"].get("primary_segment"),
            "status": v["status"],
        }
        for k, v in _drafts.items()
    ]
