"""
Mock email delivery service (FR-10).
Never actually sends. Logs everything to audit trail.
Blocks sending if required checks have not passed.
"""
from __future__ import annotations
from app import config
from app import audit


def send(
    draft_id: str,
    to_email: str,
    subject: str,
    body: str,
    status: str,          # must be "approved"
    safety_passed: bool,
) -> dict:
    """
    Returns {sent: bool, reason: str}.
    Will NOT send unless status == 'approved' AND safety_passed == True.
    """
    if not config.MOCK_EMAIL:
        # In a real deployment, integrate SMTP/SES here
        raise RuntimeError("Real email sending not implemented in this prototype")

    # Guard: all checks must pass
    if status != "approved":
        reason = f"Delivery blocked: status is '{status}', not 'approved'"
        audit.log_send(draft_id, "blocked", reason)
        return {"sent": False, "reason": reason}

    if not safety_passed:
        reason = "Delivery blocked: safety check did not pass"
        audit.log_send(draft_id, "blocked", reason)
        return {"sent": False, "reason": reason}

    # Mock send
    print(f"[MOCK EMAIL] To: {to_email} | Subject: {subject}")
    audit.log_send(draft_id, "sent_mock", f"Mock delivery to {to_email}")
    return {"sent": True, "reason": f"Mock delivery recorded for {to_email}"}
