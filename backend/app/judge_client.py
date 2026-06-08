import os
import logging

import httpx

from log import logger

async def call_judge(alert, decision) -> dict | None:
    """POST alert + decision to the judge service. Returns verdict dict or None on failure."""
    url = os.getenv("JUDGE_SERVICE_URL")
    if not url:
        logger.warning("JUDGE_SERVICE_URL not set — skipping judge call")
        return None

    payload = {
        "alert": {
            "id": alert.id,
            "amount": alert.amount,
            "counterparty": alert.counterparty,
            "counterparty_country": alert.counterparty_country,
            "typology": alert.typology,
            "customer_baseline_avg": alert.customer_baseline_avg,
        },
        "decision": {
            "outcome": decision.outcome,
            "confidence": decision.confidence,
            "reasoning": decision.reasoning,
            "mcp_queries": [
                q.model_dump(mode="json") if hasattr(q, "model_dump") else q
                for q in (decision.mcp_queries or [])
            ],
        },
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(f"{url}/judge", json=payload)
            resp.raise_for_status()
            return resp.json()
    except Exception as exc:
        logger.error("judge service call failed: %s", exc)
        return None
