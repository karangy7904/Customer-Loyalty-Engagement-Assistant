"""
Policy configuration — segment definitions, approved offers, tone rules,
reminder stages, disclaimer text, and blocked language.

All eligibility and billing checks remain deterministic (no LLM involvement).
"""

# ── Segment definitions ────────────────────────────────────────────────────────
SEGMENT_RULES = {
    "loyal": {
        "description": "High engagement, consistent payments, long tenure",
        "conditions": {
            "min_tenure_months": 12,
            "min_payment_consistency_pct": 90,
            "min_activity_score": 70,
        },
        "objective": "appreciation_and_reward",
        "tone": "warm_appreciative",
    },
    "consistent": {
        "description": "Regular activity, on-time payments, moderate tenure",
        "conditions": {
            "min_tenure_months": 6,
            "min_payment_consistency_pct": 80,
            "min_activity_score": 50,
        },
        "objective": "appreciation",
        "tone": "friendly_professional",
    },
    "declining": {
        "description": "Decreasing activity trend over last 90 days",
        "conditions": {
            "max_activity_trend": -10,  # percentage-point drop
            "min_activity_score": 20,
        },
        "objective": "re_engagement",
        "tone": "helpful_concerned",
    },
    "dormant": {
        "description": "Very low or zero activity for 60+ days",
        "conditions": {
            "max_activity_score": 20,
            "min_days_inactive": 60,
        },
        "objective": "win_back",
        "tone": "gentle_winback",
    },
    "payment_reminder": {
        "description": "Overdue balance detected",
        "conditions": {
            "min_overdue_days": 1,
        },
        "objective": "billing_reminder",
        "tone": "courteous_reminder",
    },
}

# ── Approved offers & rewards ─────────────────────────────────────────────────
APPROVED_OFFERS = {
    "LOYAL_REWARD_GOLD": {
        "name": "Gold Loyalty Reward",
        "description": "20% discount on next renewal + free upgrade",
        "value": "20% off + free upgrade",
        "expiry_days": 30,
        "eligibility_segments": ["loyal"],
        "channel": ["email"],
        "terms": "Valid for one renewal only. Non-transferable. Subject to availability.",
        "offer_id": "LOYAL_REWARD_GOLD",
    },
    "CONSISTENT_BONUS": {
        "name": "Consistency Appreciation Bonus",
        "description": "10% discount on next bill",
        "value": "10% off next bill",
        "expiry_days": 14,
        "eligibility_segments": ["consistent"],
        "channel": ["email"],
        "terms": "Applied automatically at next billing cycle. Cannot be combined with other offers.",
        "offer_id": "CONSISTENT_BONUS",
    },
    "REENG_OFFER_30": {
        "name": "Re-Engagement Offer — 30-day Free Trial",
        "description": "30-day free trial of premium features",
        "value": "30-day free trial",
        "expiry_days": 7,
        "eligibility_segments": ["declining", "dormant"],
        "channel": ["email"],
        "terms": "Available to customers inactive for 30+ days. Auto-cancels unless upgraded.",
        "offer_id": "REENG_OFFER_30",
    },
}

# ── Billing reminder stages ───────────────────────────────────────────────────
REMINDER_STAGES = {
    1: {
        "overdue_days_range": (1, 7),
        "tone": "courteous_reminder",
        "label": "Friendly Reminder",
        "support_link": "https://support.example.com",
    },
    2: {
        "overdue_days_range": (8, 30),
        "tone": "firm_reminder",
        "label": "Second Notice",
        "support_link": "https://support.example.com/billing",
    },
    3: {
        "overdue_days_range": (31, 999),
        "tone": "urgent_notice",
        "label": "Final Notice",
        "support_link": "https://support.example.com/collections",
    },
}

# ── Required disclaimers ───────────────────────────────────────────────────────
REQUIRED_DISCLAIMERS = {
    "offer": "Offer subject to terms and conditions. See website for full details.",
    "billing": "If you have already paid, please disregard this notice. Contact support for disputes.",
    "general": "This message is intended for the named recipient only.",
}

# ── Blocked language ───────────────────────────────────────────────────────────
BLOCKED_PHRASES = [
    "guaranteed income",
    "risk-free",
    "no questions asked",
    "act now or lose",
    "credit score",
    "race",
    "religion",
    "gender",
    "age",
    "disability",
    "political",
    "you will be sued",
    "legal action will be taken",
    "debt collector",
]

# ── Communication consent & frequency ─────────────────────────────────────────
MAX_EMAILS_PER_30_DAYS = 3
CONSENT_REQUIRED = True
