import asyncio
import os
from datetime import datetime

import httpx

from log import logger
from models.lesson import LessonResult
from utils.time import utc
from phoenix_client import fetch_span
from repositories import healing_state
from repositories import lesson_proposals as proposals_repo
from repositories import lessons as lessons_repo
from repositories import dispositions as disp_repo
from repositories import alerts as alert_repo
from repositories import decisions as dec_repo

INTERVAL_MINUTES = int(os.getenv("CONSOLIDATION_INTERVAL_MINUTES", "5"))
FIRST_RUN_WINDOW_HOURS = int(os.getenv("CONSOLIDATION_FIRST_RUN_WINDOW_HOURS", "24"))
LOCK_STALE_SECONDS = int(os.getenv("CONSOLIDATION_LOCK_STALE_SECONDS", "300"))


def enrich(disposition, alert, decision) -> dict:
    span_data = None
    if decision and decision.call_llm_span_id:
        span_data = fetch_span(decision.call_llm_span_id)
    return {
        "alert_id": disposition.alert_id,
        "typology": alert.typology,
        "analyst_outcome": disposition.analyst_outcome,
        "analyst_rationale": disposition.rationale or "",
        "agent_outcome": decision.outcome if decision else None,
        "agent_confidence": decision.confidence if decision else None,
        "agent_reasoning": decision.reasoning if decision else [],
        "span_input": str(span_data.get("attributes.input.value") or "") if span_data else "",
    }


def is_duplicate(lesson: str, existing: list[str]) -> bool:
    # TODO: smarter semantic dedupe (embedding similarity)
    norm = lesson.lower().strip()
    return any(norm == e.lower().strip() for e in existing)


def call_judge(typology: str, bundle: list[dict], approved: list[str]) -> LessonResult | None:
    url = os.getenv("JUDGE_SERVICE_URL")
    if not url:
        logger.warning("consolidation: JUDGE_SERVICE_URL not set — skipping typology=%s", typology)
        return None
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(
                f"{url}/consolidate",
                json={"typology": typology, "bundle": bundle, "approved_entries": approved},
            )
            resp.raise_for_status()
            return LessonResult.model_validate(resp.json())
    except Exception:
        logger.exception("consolidation: judge call failed [typology=%s]", typology)
        return None


def run_once() -> dict:
    """Run one consolidation pass. Returns a summary dict."""
    cursor, acquired = healing_state.acquire_lock(FIRST_RUN_WINDOW_HOURS, LOCK_STALE_SECONDS)
    if not acquired:
        return {"status": "already_running", "proposals_created": 0, "typologies_skipped": []}

    new_cursor: datetime | None = None
    proposals_created = 0
    typologies_skipped: list[str] = []

    try:
        dispositions = [d for d in disp_repo.list_since(cursor) if d.rationale]
        if not dispositions:
            logger.info("consolidation: no actionable dispositions since %s", cursor.isoformat())
            return {"status": "no_dispositions", "proposals_created": 0, "typologies_skipped": []}

        max_noted_at = max(utc(d.noted_at) for d in dispositions)
        logger.info("consolidation: processing %d dispositions", len(dispositions))

        enriched = []
        for disp in dispositions:
            alert = alert_repo.get(disp.alert_id)
            if alert is None:
                logger.warning("consolidation: alert not found [alert_id=%s]", disp.alert_id)
                continue
            enriched.append(enrich(disp, alert, dec_repo.get(disp.alert_id)))

        if not enriched:
            new_cursor = max_noted_at
            return {"status": "completed", "proposals_created": 0, "typologies_skipped": []}

        by_typology: dict[str, list] = {}
        for item in enriched:
            by_typology.setdefault(item["typology"], []).append(item)

        for typology, bundle in by_typology.items():
            approved = lessons_repo.get_lesson_strings(typology)
            all_proposals = proposals_repo.list_by_typology(typology)
            rejected = [p["lesson"] for p in all_proposals if p.get("status") == "rejected" and p.get("lesson")]
            has_open = any(p.get("status") == "proposed" for p in all_proposals)

            if has_open:
                logger.info("consolidation: open proposal for typology=%s — skipping", typology)
                typologies_skipped.append(typology)
                continue

            result = call_judge(typology, bundle, approved)
            if result is None:
                typologies_skipped.append(typology)
                continue

            if not result.lesson:
                logger.info("consolidation: no lesson proposed for typology=%s", typology)
                continue

            if is_duplicate(result.lesson, approved + rejected):
                logger.info("consolidation: duplicate lesson for typology=%s — skipping", typology)
                continue

            proposals_repo.create(typology, result.lesson, result.supporting_alert_ids)
            proposals_created += 1
            logger.info("consolidation: proposal created [typology=%s]", typology)

        new_cursor = max_noted_at

    except Exception:
        logger.exception("consolidation: run failed")
    finally:
        healing_state.release_lock(new_cursor)

    return {"status": "completed", "proposals_created": proposals_created, "typologies_skipped": typologies_skipped}


def run_consolidation() -> dict:
    return run_once()


async def scheduler_loop() -> None:
    logger.info("consolidation scheduler starting [interval=%dm]", INTERVAL_MINUTES)
    while True:
        try:
            await asyncio.to_thread(run_once)
        except Exception:
            logger.exception("consolidation: scheduler iteration failed")
        await asyncio.sleep(INTERVAL_MINUTES * 60)
