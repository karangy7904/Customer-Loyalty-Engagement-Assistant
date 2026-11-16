"""
Audit logger — append-only JSONL (FR-09).
Records prompt/template version, model version, evidence fields,
policy decisions, output, reviewer action, and send status.
Personal data is minimised (no full PII logged).
"""
from __future__ import annotations
import json, uuid
from datetime import datetime, timezone
from pathlib import Path

AUDIT_FILE = Path("audit_log.jsonl")
MODEL_VERSION = "amazon.nova-pro-v1:0"
EMBED_VERSION = "amazon.titan-embed-text-v2:0"
TEMPLATE_VERSION = "v1.0"


def _safe_profile(profile: dict) -> dict:
    """Mask sensitive fields before logging."""
    p = dict(profile)
    for field in ("phone", "address", "ssn", "dob"):
        if field in p:
            p[field] = "***"
    # Keep only first 3 chars of customer_id
    if "customer_id" in p:
        p["customer_id"] = str(p["customer_id"])[:6] + "***"
    return p


def log_draft(
    profile: dict,
    classification: dict,
    strategy: dict,
    offer: dict | None,
    subject: str,
    body: str,
    safety: dict,
    status: str,
    draft_id: str = None,
) -> str:
    draft_id = draft_id or str(uuid.uuid4())[:8]
    entry = {
        "event": "draft_generated",
        "draft_id": draft_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "template_version": TEMPLATE_VERSION,
        "llm_model": MODEL_VERSION,
        "embed_model": EMBED_VERSION,
        "profile_summary": _safe_profile(profile),
        "classification": classification,
        "strategy": strategy,
        "offer_id": offer.get("offer_id") if offer else None,
        "subject_preview": subject[:60],
        "body_length": len(body),
        "safety_passed": safety.get("passed"),
        "safety_issues": safety.get("issues", []),
        "status": status,
    }
    _append(entry)
    return draft_id


def log_review(
    draft_id: str,
    action: str,              # approved | rejected | edited
    reviewer_note: str = "",
    edited_body: str = None,
) -> None:
    entry = {
        "event": "reviewer_action",
        "draft_id": draft_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "reviewer_note": reviewer_note[:500] if reviewer_note else "",
        "body_edited": edited_body is not None,
        "edited_body_length": len(edited_body) if edited_body else 0,
    }
    _append(entry)


def log_send(draft_id: str, status: str, reason: str = "") -> None:
    entry = {
        "event": "send_attempt",
        "draft_id": draft_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "send_status": status,   # sent_mock | blocked
        "reason": reason,
    }
    _append(entry)


def _append(entry: dict) -> None:
    with AUDIT_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
