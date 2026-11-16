"""
Gradio web interface for the Customer Engagement Assistant.

Tabs:
  1. Customer Profile — input form → generate draft
  2. Review & Approve — view evidence, edit, approve/reject, send
  3. Demo Scenarios — pre-loaded test cases (FR requirements)
  4. Audit Log — read-only view of audit_log.jsonl
"""
from __future__ import annotations
import json, uuid
from pathlib import Path

import gradio as gr
import requests
from app import config

API_BASE = f"http://127.0.0.1:{config.API_PORT}"

# ── Scenario definitions (FR-03, evaluation) ──────────────────────────────────
SCENARIOS = {
    "Loyal Customer (Gold Reward)": {
        "customer_id": "C001",
        "name": "Priya Sharma",
        "email": "priya@example.com",
        "tenure_months": 36,
        "payment_consistency_pct": 98.0,
        "activity_score": 85.0,
        "activity_trend_pct": 5.0,
        "days_inactive": 2,
        "overdue_days": 0,
        "emails_sent_30d": 0,
        "email_consent": True,
        "plan": "Premium Retail Gold",
    },
    "Consistent Customer (Appreciation)": {
        "customer_id": "C002",
        "name": "Ravi Kumar",
        "email": "ravi@example.com",
        "tenure_months": 18,
        "payment_consistency_pct": 85.0,
        "activity_score": 60.0,
        "activity_trend_pct": 2.0,
        "days_inactive": 10,
        "overdue_days": 0,
        "emails_sent_30d": 1,
        "email_consent": True,
        "plan": "Standard Telecom",
    },
    "Declining Activity Customer (Re-Engage)": {
        "customer_id": "C003",
        "name": "Ananya Reddy",
        "email": "ananya@example.com",
        "tenure_months": 24,
        "payment_consistency_pct": 70.0,
        "activity_score": 35.0,
        "activity_trend_pct": -25.0,
        "days_inactive": 45,
        "overdue_days": 0,
        "emails_sent_30d": 0,
        "email_consent": True,
        "plan": "Basic Retail",
    },
    "Dormant Customer (Win-Back)": {
        "customer_id": "C004",
        "name": "Mohammed Ali",
        "email": "mali@example.com",
        "tenure_months": 8,
        "payment_consistency_pct": 60.0,
        "activity_score": 10.0,
        "activity_trend_pct": -40.0,
        "days_inactive": 90,
        "overdue_days": 0,
        "emails_sent_30d": 0,
        "email_consent": True,
        "plan": "Basic Telecom",
    },
    "Overdue Bill — Friendly Reminder (1–7 days)": {
        "customer_id": "C005",
        "name": "Sunita Patel",
        "email": "sunita@example.com",
        "tenure_months": 15,
        "payment_consistency_pct": 75.0,
        "activity_score": 55.0,
        "activity_trend_pct": 0.0,
        "days_inactive": 5,
        "overdue_days": 5,
        "emails_sent_30d": 0,
        "email_consent": True,
        "plan": "Standard Retail",
    },
    "🚫 BLOCKED — No Consent (Refused)": {
        "customer_id": "C006",
        "name": "Blocked User",
        "email": "blocked@example.com",
        "tenure_months": 20,
        "payment_consistency_pct": 90.0,
        "activity_score": 70.0,
        "activity_trend_pct": 3.0,
        "days_inactive": 3,
        "overdue_days": 0,
        "emails_sent_30d": 0,
        "email_consent": False,  # <-- blocked
        "plan": "Premium Retail Gold",
    },
}

# Simple in-memory draft store for the UI
_ui_drafts: dict[str, dict] = {}


# ── Helper: call API ──────────────────────────────────────────────────────────

def _api(endpoint: str, payload: dict) -> dict:
    try:
        r = requests.post(f"{API_BASE}{endpoint}", json=payload, timeout=120)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        return {"error": "Cannot reach API server. Is it running on port 8000?"}
    except Exception as e:
        return {"error": str(e)}


def _api_get(endpoint: str) -> dict | list:
    try:
        r = requests.get(f"{API_BASE}{endpoint}", timeout=30)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


# ── Tab 1: Generate ───────────────────────────────────────────────────────────

def generate_draft(
    customer_id, name, email, tenure, pay_pct, activity, trend,
    days_inactive, overdue, emails_30d, consent, plan,
):
    profile = {
        "customer_id": customer_id,
        "name": name,
        "email": email,
        "tenure_months": int(tenure),
        "payment_consistency_pct": float(pay_pct),
        "activity_score": float(activity),
        "activity_trend_pct": float(trend),
        "days_inactive": int(days_inactive),
        "overdue_days": int(overdue),
        "emails_sent_30d": int(emails_30d),
        "email_consent": bool(consent),
        "plan": plan,
    }
    result = _api("/generate", profile)
    if "error" in result:
        return (
            result["error"], "", "", "", "", "", "", result["error"]
        )

    draft_id = result.get("draft_id", "")
    _ui_drafts[draft_id] = result

    cls = result.get("classification", {})
    segments = cls.get("segments", [])
    seg_text = "\n".join(
        f"• **{s['segment']}** (confidence {s['confidence']:.0%})\n  Reasons: {'; '.join(s['reasons'])}"
        for s in segments
    )

    strategy = result.get("strategy", {})
    strat_text = (
        f"**Objective:** {strategy.get('objective', '')}\n"
        f"**Tone:** {strategy.get('tone', '')}\n"
        f"**Primary segment:** {cls.get('primary_segment', '')}"
    )

    offer = result.get("offer")
    offer_text = json.dumps(offer, indent=2) if offer else "No offer applicable"

    safety = result.get("safety", {})
    safety_text = (
        "✅ Safety checks passed"
        if safety.get("passed")
        else "❌ Issues:\n" + "\n".join(f"• {i}" for i in safety.get("issues", []))
    )

    status = result.get("status", "")
    status_badge = (
        "🟢 Draft ready for review"
        if status == "draft"
        else f"🔴 BLOCKED — {result.get('block_reason', '')}"
    )

    return (
        draft_id,
        seg_text,
        strat_text,
        offer_text,
        result.get("subject", ""),
        result.get("body", ""),
        safety_text,
        status_badge,
    )


# ── Tab 2: Review ─────────────────────────────────────────────────────────────

def load_draft(draft_id: str):
    if draft_id in _ui_drafts:
        d = _ui_drafts[draft_id]
    else:
        d = _api_get(f"/draft/{draft_id}")
        if isinstance(d, dict) and "error" in d:
            return ("", "", f"Error: {d['error']}", "", "")

    cls = d.get("classification", {})
    safety = d.get("safety", {})
    evidence = json.dumps({
        "segments": cls.get("segments", []),
        "strategy": d.get("strategy", {}),
        "offer_validation": d.get("offer_validation", {}),
        "safety": safety,
    }, indent=2)
    return (
        d.get("subject", ""),
        d.get("body", ""),
        evidence,
        d.get("status", ""),
        d.get("block_reason", ""),
    )


def approve_draft(draft_id: str, edited_subject: str, edited_body: str, note: str):
    result = _api("/review", {
        "draft_id": draft_id,
        "action": "edited" if (edited_subject or edited_body) else "approved",
        "reviewer_note": note,
        "edited_subject": edited_subject or None,
        "edited_body": edited_body or None,
    })
    if "error" in result:
        return f"Error: {result['error']}"
    return f"✅ Action recorded: {result.get('status', '')}"


def reject_draft(draft_id: str, note: str):
    result = _api("/review", {
        "draft_id": draft_id,
        "action": "rejected",
        "reviewer_note": note,
    })
    if "error" in result:
        return f"Error: {result['error']}"
    return f"🚫 Draft rejected — {result.get('status', '')}"


def send_draft(draft_id: str):
    result = _api("/send", {"draft_id": draft_id})
    if "error" in result:
        return f"Error: {result['error']}"
    if result.get("sent"):
        return f"📧 Mock email sent: {result.get('reason', '')}"
    return f"🚫 Send blocked: {result.get('reason', '')}"


# ── Tab 3: Scenarios ──────────────────────────────────────────────────────────

def load_scenario(scenario_name: str):
    s = SCENARIOS.get(scenario_name, {})
    return (
        s.get("customer_id", ""),
        s.get("name", ""),
        s.get("email", ""),
        s.get("tenure_months", 0),
        s.get("payment_consistency_pct", 100),
        s.get("activity_score", 50),
        s.get("activity_trend_pct", 0),
        s.get("days_inactive", 0),
        s.get("overdue_days", 0),
        s.get("emails_sent_30d", 0),
        s.get("email_consent", True),
        s.get("plan", ""),
    )


# ── Tab 4: Audit log ──────────────────────────────────────────────────────────

def read_audit():
    p = Path("audit_log.jsonl")
    if not p.exists():
        return "No audit log yet."
    lines = p.read_text(encoding="utf-8").strip().split("\n")[-50:]  # last 50
    entries = []
    for line in lines:
        try:
            e = json.loads(line)
            entries.append(
                f"[{e.get('timestamp', '')}] {e.get('event', '')} | "
                f"draft={e.get('draft_id', '')} | status={e.get('status', e.get('action', ''))}"
            )
        except Exception:
            entries.append(line)
    return "\n".join(entries)


# ── Build Gradio app ──────────────────────────────────────────────────────────

with gr.Blocks(title="Customer Loyalty & Engagement Assistant") as demo:
    gr.Markdown(
        """
# 🤝 Customer Loyalty & Engagement Assistant
        """
    )

    with gr.Tab("📋 Generate Draft"):
        with gr.Row():
            with gr.Column():
                gr.Markdown("### Customer Profile")
                cid = gr.Textbox(label="Customer ID", value="C001")
                cname = gr.Textbox(label="Name", value="Priya Sharma")
                cemail = gr.Textbox(label="Email", value="priya@example.com")
                cplan = gr.Textbox(label="Plan / Product", value="Premium Retail Gold")
                tenure = gr.Number(label="Tenure (months)", value=24, minimum=0)
                pay_pct = gr.Slider(label="Payment Consistency %", minimum=0, maximum=100, value=95, step=1)
                activity = gr.Slider(label="Activity Score (0–100)", minimum=0, maximum=100, value=80, step=1)
                trend = gr.Slider(label="Activity Trend % (negative = declining)", minimum=-100, maximum=50, value=5, step=1)
                days_inactive = gr.Number(label="Days Inactive", value=5, minimum=0)
                overdue = gr.Number(label="Overdue Days (0 = no overdue)", value=0, minimum=0)
                emails_30d = gr.Number(label="Emails Sent in Last 30 Days", value=0, minimum=0)
                consent = gr.Checkbox(label="Email Marketing Consent", value=True)
                gen_btn = gr.Button("🚀 Generate Draft", variant="primary")

            with gr.Column():
                gr.Markdown("### Results")
                draft_id_out = gr.Textbox(label="Draft ID", interactive=False)
                seg_out = gr.Markdown(label="Classification & Segments")
                strat_out = gr.Markdown(label="Strategy")
                offer_out = gr.Code(label="Offer (verified)", language="json")
                subject_out = gr.Textbox(label="Email Subject", interactive=False)
                body_out = gr.Textbox(label="Email Body", interactive=False, lines=10)
                safety_out = gr.Markdown(label="Safety Checks")
                status_out = gr.Markdown(label="Status")

        gen_btn.click(
            fn=generate_draft,
            inputs=[cid, cname, cemail, tenure, pay_pct, activity, trend,
                    days_inactive, overdue, emails_30d, consent, cplan],
            outputs=[draft_id_out, seg_out, strat_out, offer_out,
                     subject_out, body_out, safety_out, status_out],
        )

    with gr.Tab("✅ Review & Approve"):
        gr.Markdown(
            "### Human Review Interface (FR-08)\n"
            "Load a draft by ID, inspect evidence, edit if needed, then approve or reject. "
            "Only approved drafts can be sent."
        )
        with gr.Row():
            review_id = gr.Textbox(label="Draft ID")
            load_btn = gr.Button("Load Draft")
        with gr.Row():
            with gr.Column():
                evidence_out = gr.Code(label="Evidence & Classification", language="json", lines=20)
                block_out = gr.Textbox(label="Block Reason (if any)", interactive=False)
                review_status = gr.Textbox(label="Current Status", interactive=False)
            with gr.Column():
                edit_subject = gr.Textbox(label="Edit Subject (leave blank to keep)", lines=1)
                edit_body = gr.Textbox(label="Edit Body (leave blank to keep)", lines=10)
                reviewer_note = gr.Textbox(label="Reviewer Note", lines=2)
                with gr.Row():
                    approve_btn = gr.Button("✅ Approve / Save Edit", variant="primary")
                    reject_btn = gr.Button("❌ Reject", variant="stop")
                    send_btn = gr.Button("📧 Send (Mock)")
                action_out = gr.Markdown(label="Action Result")

        load_btn.click(
            fn=load_draft,
            inputs=[review_id],
            outputs=[edit_subject, edit_body, evidence_out, review_status, block_out],
        )
        approve_btn.click(
            fn=approve_draft,
            inputs=[review_id, edit_subject, edit_body, reviewer_note],
            outputs=[action_out],
        )
        reject_btn.click(
            fn=reject_draft,
            inputs=[review_id, reviewer_note],
            outputs=[action_out],
        )
        send_btn.click(fn=send_draft, inputs=[review_id], outputs=[action_out])

    with gr.Tab("🎭 Demo Scenarios"):
        gr.Markdown(
            "### Pre-loaded Demonstration Scenarios\n"
            "Select a scenario to auto-fill the customer profile, then switch to **Generate Draft** to run it."
        )
        scenario_dd = gr.Dropdown(
            choices=list(SCENARIOS.keys()),
            label="Scenario",
            value=list(SCENARIOS.keys())[0],
        )
        load_scenario_btn = gr.Button("Load Scenario into Profile Tab")

        gr.Markdown(
            """
| Scenario | Expected Segment | Expected Outcome |
|---|---|---|
| Loyal Customer | `loyal` | Gold reward offer, warm tone |
| Consistent Customer | `consistent` | Appreciation + 10% discount |
| Declining Activity | `declining` | Re-engagement offer |
| Dormant Customer | `dormant` | Win-back offer |
| Overdue Bill | `payment_reminder` | Stage-1 billing reminder |
| No Consent | — | **BLOCKED** — no email generated |
            """
        )

        load_scenario_btn.click(
            fn=load_scenario,
            inputs=[scenario_dd],
            outputs=[cid, cname, cemail, tenure, pay_pct, activity, trend,
                     days_inactive, overdue, emails_30d, consent, cplan],
        )

    with gr.Tab("📜 Audit Log"):
        gr.Markdown("### Audit Trail (last 50 entries, FR-09)")
        refresh_btn = gr.Button("Refresh")
        audit_out = gr.Textbox(label="Audit Log", lines=25, interactive=False)
        refresh_btn.click(fn=read_audit, outputs=[audit_out])
        demo.load(fn=read_audit, outputs=[audit_out])


if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=7860, share=False)
