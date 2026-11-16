"""
Deterministic eligibility, offer validation, billing checks,
safety/compliance checks, and duplicate-outreach guard (FR-05, FR-06, FR-07).
All logic is deterministic — no LLM involvement.
"""
from __future__ import annotations
import re
from app.policy import (
    APPROVED_OFFERS,
    REMINDER_STAGES,
    BLOCKED_PHRASES,
    REQUIRED_DISCLAIMERS,
    MAX_EMAILS_PER_30_DAYS,
    CONSENT_REQUIRED,
)


# ── Offer eligibility ─────────────────────────────────────────────────────────

def validate_offer(offer_id: str, segment: str, profile: dict) -> dict:
    """Returns {valid: bool, offer: dict|None, reason: str}."""
    if offer_id not in APPROVED_OFFERS:
        return {"valid": False, "offer": None, "reason": f"Unknown offer ID: {offer_id}"}
    offer = APPROVED_OFFERS[offer_id]
    if profile.get("overdue_days", 0) > 0:
        return {
            "valid": False,
            "offer": offer,
            "reason": f"Customer has overdue balance ({profile.get('overdue_days')} days); promotional offers strictly locked.",
        }
    if segment not in offer["eligibility_segments"]:
        return {
            "valid": False,
            "offer": offer,
            "reason": f"Offer {offer_id} not eligible for segment '{segment}' "
                      f"(eligible: {offer['eligibility_segments']})",
        }
    return {"valid": True, "offer": offer, "reason": "Offer eligible"}


def best_offer_for_segment(segment: str) -> dict | None:
    """Return first approved offer matching the segment, or None."""
    for oid, offer in APPROVED_OFFERS.items():
        if segment in offer["eligibility_segments"]:
            return {**offer, "offer_id": oid}
    return None


# ── Billing reminder controls (FR-06) ─────────────────────────────────────────

def billing_reminder_config(overdue_days: int) -> dict:
    for stage, cfg in REMINDER_STAGES.items():
        lo, hi = cfg["overdue_days_range"]
        if lo <= overdue_days <= hi:
            return {**cfg, "stage": stage}
    return {**REMINDER_STAGES[3], "stage": 3}


# ── Safety & compliance (FR-07) ───────────────────────────────────────────────

def safety_check(text: str, profile: dict, segment: str, email_count_30d: int = 0) -> dict:
    """
    Returns {passed: bool, issues: [str]}.
    Checks: blocked phrases, consent, duplicate outreach, missing disclaimers.
    """
    issues = []
    lower = text.lower()

    # Blocked phrases (whole word boundary check to avoid false positives like 're-engage')
    for phrase in BLOCKED_PHRASES:
        if re.search(rf"\b{re.escape(phrase)}\b", lower):
            issues.append(f"Blocked phrase detected: '{phrase}'")

    # Consent
    if CONSENT_REQUIRED and not profile.get("email_consent", True):
        issues.append("Customer has not given email consent — message blocked")

    # Duplicate outreach
    if email_count_30d >= MAX_EMAILS_PER_30_DAYS:
        issues.append(
            f"Contact frequency limit reached: {email_count_30d} emails in last 30 days "
            f"(max {MAX_EMAILS_PER_30_DAYS})"
        )

    # Disclaimer presence
    if segment == "payment_reminder" and REQUIRED_DISCLAIMERS["billing"].lower() not in lower:
        issues.append("Missing required billing disclaimer")

    if segment in ("loyal", "consistent", "declining", "dormant") and REQUIRED_DISCLAIMERS["offer"].lower() not in lower:
        issues.append("Missing required offer disclaimer")

    return {"passed": len(issues) == 0, "issues": issues}


def required_disclaimer(segment: str) -> str:
    if segment == "payment_reminder":
        return REQUIRED_DISCLAIMERS["billing"]
    return REQUIRED_DISCLAIMERS["offer"]
