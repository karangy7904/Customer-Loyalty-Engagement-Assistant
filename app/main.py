"""
Application entry point.
Launches FastAPI (port 8000) and Gradio UI (port 7860) in separate threads.
"""
import threading
import uvicorn
from app.api.server import app as fastapi_app
from app.ui import demo


def _run_api():
    from app import config
    uvicorn.run(fastapi_app, host="0.0.0.0", port=config.API_PORT, log_level="info")


def main():
    # Seed ChromaDB with sample campaign data at startup
    _seed_campaigns()

    # Start FastAPI in background thread
    t = threading.Thread(target=_run_api, daemon=True)
    t.start()

    import time; time.sleep(1.5)   # wait for API to be ready

    # Launch Gradio (blocking)
    from app import config
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        root_path=config.ROOT_PATH if config.ROOT_PATH else None,
        share=False,
    )


def _seed_campaigns():
    """Index a few sample campaign chunks into ChromaDB at startup."""
    from app.vector_store import index_chunks
    sample_chunks = [
        {
            "chunk_id": "campaign-loyal-001",
            "text": (
                "Gold Loyalty Reward programme: Customers with 12+ months tenure and 90%+ payment consistency "
                "are eligible for a 20% discount on their next renewal plus a free tier upgrade. "
                "Offer ID: LOYAL_REWARD_GOLD. Valid for 30 days after notification. Terms apply."
            ),
            "metadata": {"segment": "loyal", "offer_id": "LOYAL_REWARD_GOLD", "category": "reward"},
        },
        {
            "chunk_id": "campaign-consistent-001",
            "text": (
                "Consistency Appreciation Bonus: Customers maintaining 80%+ payment consistency for 6+ months "
                "receive a 10% discount applied automatically at the next billing cycle. "
                "Offer ID: CONSISTENT_BONUS. Cannot be combined with other discounts."
            ),
            "metadata": {"segment": "consistent", "offer_id": "CONSISTENT_BONUS", "category": "appreciation"},
        },
        {
            "chunk_id": "campaign-reeng-001",
            "text": (
                "Re-Engagement Campaign: Customers with declining or dormant activity are offered a "
                "30-day free trial of premium features (Offer ID: REENG_OFFER_30). "
                "Available for customers inactive 30+ days. Auto-cancels unless upgraded before trial end."
            ),
            "metadata": {"segment": "declining", "offer_id": "REENG_OFFER_30", "category": "re-engagement"},
        },
        {
            "chunk_id": "campaign-billing-001",
            "text": (
                "Billing reminder policy: Stage 1 (1–7 days overdue) — friendly reminder with support link. "
                "Stage 2 (8–30 days) — firm notice with payment options. "
                "Stage 3 (31+ days) — urgent final notice. All reminders must include the billing disclaimer "
                "and dispute support link."
            ),
            "metadata": {"segment": "payment_reminder", "category": "billing"},
        },
        {
            "chunk_id": "policy-tone-001",
            "text": (
                "Communication tone guidelines: Loyal and consistent customers — warm, appreciative tone. "
                "Declining and dormant customers — helpful, non-pushy re-engagement tone. "
                "Billing reminders — courteous and factual; never threatening. "
                "All messages must avoid prohibited language and include required disclaimers."
            ),
            "metadata": {"segment": "all", "category": "policy"},
        },
    ]
    try:
        index_chunks(sample_chunks)
        print("[CEA] Campaign data seeded into ChromaDB ✓")
    except Exception as e:
        print(f"[CEA] Warning: Could not seed ChromaDB: {e}")


if __name__ == "__main__":
    main()
