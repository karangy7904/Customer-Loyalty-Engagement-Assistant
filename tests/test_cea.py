"""
Unit tests for Customer Loyalty & Engagement Assistant.
"""
import pytest
from app.classifier import classify
from app.guardrails import validate_offer, safety_check, required_disclaimer


def test_classify_loyal():
    profile = {
        "customer_id": "C001",
        "tenure_months": 24,
        "payment_consistency_pct": 95.0,
        "activity_score": 80.0,
        "overdue_days": 0,
        "email_consent": True,
    }
    result = classify(profile)
    assert result["primary_segment"] == "loyal"
    assert result["has_consent"] is True


def test_classify_consistent():
    profile = {
        "customer_id": "C002",
        "tenure_months": 12,
        "payment_consistency_pct": 85.0,
        "activity_score": 60.0,
        "overdue_days": 0,
        "email_consent": True,
    }
    result = classify(profile)
    assert result["primary_segment"] == "consistent"


def test_classify_declining():
    profile = {
        "customer_id": "C003",
        "tenure_months": 15,
        "payment_consistency_pct": 70.0,
        "activity_score": 35.0,
        "activity_trend_pct": -20.0,
        "overdue_days": 0,
        "email_consent": True,
    }
    result = classify(profile)
    assert result["primary_segment"] == "declining"


def test_classify_overdue_priority():
    # Overdue MUST strictly override loyalty
    profile = {
        "customer_id": "C004",
        "tenure_months": 36,
        "payment_consistency_pct": 98.0,
        "activity_score": 90.0,
        "overdue_days": 10,
        "email_consent": True,
    }
    result = classify(profile)
    assert result["primary_segment"] == "payment_reminder"
    assert result["reminder_stage"] == 2


def test_validate_offer_eligibility():
    profile = {"overdue_days": 0}
    res = validate_offer("LOYAL_REWARD_GOLD", "loyal", profile)
    assert res["valid"] is True

    # Ineligible segment
    res2 = validate_offer("LOYAL_REWARD_GOLD", "dormant", profile)
    assert res2["valid"] is False

    # Overdue lock
    res3 = validate_offer("LOYAL_REWARD_GOLD", "loyal", {"overdue_days": 5})
    assert res3["valid"] is False


def test_safety_check_consent():
    profile = {"email_consent": False, "overdue_days": 0}
    res = safety_check("Test text", profile, "loyal")
    assert res["passed"] is False
    assert any("consent" in issue.lower() for issue in res["issues"])


def test_safety_check_blocked_phrase():
    profile = {"email_consent": True, "overdue_days": 0}
    res = safety_check("You will be sued if you do not pay", profile, "payment_reminder")
    assert res["passed"] is False
    assert any("sued" in issue.lower() for issue in res["issues"])
