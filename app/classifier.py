"""
Deterministic customer classifier.
Assigns one or more segments with reason codes and confidence scores.
No LLM is involved — purely rule-based for auditability (FR-02).
"""
from __future__ import annotations
from typing import Any
from app.policy import SEGMENT_RULES, REMINDER_STAGES


def classify(profile: dict[str, Any]) -> dict:
    """
    Returns:
        {
          "segments": [{"segment": str, "confidence": float, "reasons": [str]}],
          "primary_segment": str,
          "reminder_stage": int | None,
        }
    """
    segments = []

    tenure = profile.get("tenure_months", 0)
    pay_pct = profile.get("payment_consistency_pct", 0)
    activity = profile.get("activity_score", 0)
    activity_trend = profile.get("activity_trend_pct", 0)
    days_inactive = profile.get("days_inactive", 0)
    overdue_days = profile.get("overdue_days", 0)
    has_consent = profile.get("email_consent", True)

    # Payment reminder — always wins if overdue
    if overdue_days > 0:
        stage = _reminder_stage(overdue_days)
        reasons = [f"Balance overdue by {overdue_days} day(s)", f"Reminder stage {stage}"]
        confidence = min(1.0, 0.7 + overdue_days / 100)
        segments.append({
            "segment": "payment_reminder",
            "confidence": round(confidence, 2),
            "reasons": reasons,
            "reminder_stage": stage,
        })

    # Loyal
    r = SEGMENT_RULES["loyal"]["conditions"]
    if tenure >= r["min_tenure_months"] and pay_pct >= r["min_payment_consistency_pct"] and activity >= r["min_activity_score"]:
        score = _score(tenure, 24, pay_pct, 100, activity, 100)
        segments.append({
            "segment": "loyal",
            "confidence": round(score, 2),
            "reasons": [
                f"Tenure {tenure} months (≥{r['min_tenure_months']})",
                f"Payment consistency {pay_pct}% (≥{r['min_payment_consistency_pct']}%)",
                f"Activity score {activity} (≥{r['min_activity_score']})",
            ],
            "reminder_stage": None,
        })
    # Consistent
    elif (
        tenure >= SEGMENT_RULES["consistent"]["conditions"]["min_tenure_months"]
        and pay_pct >= SEGMENT_RULES["consistent"]["conditions"]["min_payment_consistency_pct"]
        and activity >= SEGMENT_RULES["consistent"]["conditions"]["min_activity_score"]
    ):
        r2 = SEGMENT_RULES["consistent"]["conditions"]
        score = _score(tenure, 18, pay_pct, 100, activity, 80)
        segments.append({
            "segment": "consistent",
            "confidence": round(score, 2),
            "reasons": [
                f"Tenure {tenure} months (≥{r2['min_tenure_months']})",
                f"Payment consistency {pay_pct}% (≥{r2['min_payment_consistency_pct']}%)",
                f"Activity score {activity} (≥{r2['min_activity_score']})",
            ],
            "reminder_stage": None,
        })

    # Declining
    r3 = SEGMENT_RULES["declining"]["conditions"]
    if activity_trend <= r3["max_activity_trend"] and activity >= r3["min_activity_score"]:
        segments.append({
            "segment": "declining",
            "confidence": round(min(1.0, abs(activity_trend) / 50 + 0.4), 2),
            "reasons": [
                f"Activity trend {activity_trend:+.0f}% (threshold ≤{r3['max_activity_trend']}%)",
                f"Activity score {activity} (≥{r3['min_activity_score']})",
            ],
            "reminder_stage": None,
        })

    # Dormant
    r4 = SEGMENT_RULES["dormant"]["conditions"]
    if activity <= r4["max_activity_score"] and days_inactive >= r4["min_days_inactive"]:
        segments.append({
            "segment": "dormant",
            "confidence": round(min(1.0, days_inactive / 180), 2),
            "reasons": [
                f"Activity score {activity} (≤{r4['max_activity_score']})",
                f"Days inactive {days_inactive} (≥{r4['min_days_inactive']})",
            ],
            "reminder_stage": None,
        })

    # Fallback
    if not segments:
        segments.append({
            "segment": "consistent",
            "confidence": 0.4,
            "reasons": ["No specific pattern matched; assigned baseline segment"],
            "reminder_stage": None,
        })

    # Consent gate
    if not has_consent:
        for s in segments:
            s["consent_blocked"] = True

    # Primary = payment_reminder if overdue, otherwise highest confidence
    if overdue_days > 0:
        primary = next(s for s in segments if s["segment"] == "payment_reminder")
    else:
        primary = max(segments, key=lambda x: x["confidence"])

    return {
        "segments": segments,
        "primary_segment": primary["segment"],
        "reminder_stage": primary.get("reminder_stage"),
        "has_consent": has_consent,
    }


def _reminder_stage(overdue_days: int) -> int:
    for stage, cfg in REMINDER_STAGES.items():
        lo, hi = cfg["overdue_days_range"]
        if lo <= overdue_days <= hi:
            return stage
    return 3


def _score(v1, max1, v2, max2, v3, max3) -> float:
    return min(1.0, (v1 / max1 * 0.3 + v2 / max2 * 0.4 + v3 / max3 * 0.3))
