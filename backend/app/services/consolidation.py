import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone

import httpx

from db import get_db
from log import logger
from models.lesson import LessonResult
from utils.time import utc
from phoenix.client.types.spans import SpanQuery
from phoenix_client import client as get_phoenix_client
from phoenix_client import PHOENIX_PROJECT

INTERVAL_MINUTES = int(os.getenv("CONSOLIDATION_INTERVAL_MINUTES", "30"))
FIRST_RUN_WINDOW_HOURS = int(os.getenv("CONSOLIDATION_FIRST_RUN_WINDOW_HOURS", "24"))
LOCK_STALE_SECONDS = int(os.getenv("CONSOLIDATION_LOCK_STALE_SECONDS", "300"))

STATE_COLL = "healing_state"
STATE_DOC = "consolidation"
LESSONS_COLL = "lessons"
PROPOSALS_COLL = "lesson_proposals"


def state_ref():
    return get_db().collection(STATE_COLL).document(STATE_DOC)


def acquire_lock() -> tuple[datetime | None, bool]:
    ref = state_ref()
    now = datetime.now(timezone.utc)
    snap = ref.get()
    data = (snap.to_dict() or {}) if snap.exists else {}

    if data.get("running"):
        lock_ts = data.get("lock_ts")
        if lock_ts is not None:
            if isinstance(lock_ts, str):
                lock_ts = datetime.fromisoformat(lock_ts)
            age = (now - utc(lock_ts)).total_seconds()
            if age < LOCK_STALE_SECONDS:
                logger.info("consolidation: lock held (age=%.0fs) — skipping", age)
                return None, False
            logger.warning("consolidation: stale lock (age=%.0fs) — taking over", age)

    raw = data.get("cursor")
    if raw is None:
        cursor = now - timedelta(hours=FIRST_RUN_WINDOW_HOURS)
    elif isinstance(raw, str):
        cursor = utc(datetime.fromisoformat(raw))
    else:
        cursor = utc(raw)

    ref.set({"running": True, "lock_ts": now, "cursor": cursor})
    logger.info("consolidation: lock acquired cursor=%s", cursor.isoformat())
    return cursor, True


def release_lock(new_cursor: datetime | None) -> None:
    update: dict = {"running": False}
    if new_cursor is not None:
        update["cursor"] = new_cursor
    try:
        state_ref().update(update)
    except Exception:
        logger.exception("consolidation: lock release failed")
    logger.info(
        "consolidation: lock released cursor=%s",
        new_cursor.isoformat() if new_cursor else "(unchanged)",
    )


# Phoenix span fetch by id
def _fetch_span(span_id: str) -> dict | None:
    c = get_phoenix_client()
    if c is None:
        return None
    try:
        query = SpanQuery().where(f"context.span_id == '{span_id}'")
        df = c.spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT, query=query)
        if df is None or df.empty:
            return None

        row = df.astype(str).iloc[0].to_dict()
        return {k: (None if v in ("nan", "<NA>", "None", "") else v) for k, v in row.items()}
    except Exception:
        logger.exception("consolidation: Phoenix span fetch failed [span_id=%s]", span_id)
        return None


# per-disposition enrichment
def enrich(disposition, alert, decision) -> dict:
    span_data = None
    if decision and decision.call_llm_span_id:
        span_data = _fetch_span(decision.call_llm_span_id)
        if span_data is None:
            logger.warning(
                "consolidation: span miss [alert_id=%s span_id=%s] — rationale-only",
                disposition.alert_id,
                decision.call_llm_span_id,
            )

    return {
        "alert_id": disposition.alert_id,
        "typology": alert.typology,  # exact string from alert record, never re-derived
        "analyst_outcome": disposition.analyst_outcome,
        "analyst_rationale": disposition.rationale or "",
        "agent_outcome": decision.outcome if decision else None,
        "agent_confidence": decision.confidence if decision else None,
        "agent_reasoning": decision.reasoning if decision else [],
        "span_input": str(span_data.get("attributes.input.value") or "") if span_data else "",
    }


# Firestore lesson / proposal queries
def existing_lessons(typology: str) -> tuple[list[str], list[str], bool]:
    """Returns (approved_entries, rejected_lessons, has_open_proposal).

    INJECTION ISOLATION: approved_entries come from lessons/{typology}.entries only.
    Proposals in lesson_proposals/ are never read by the agent injection path
    (agent_client.fetch_lessons reads lessons/{typology}.entries only).
    """
    snap = get_db().collection(LESSONS_COLL).document(typology).get()
    approved: list[str] = ((snap.to_dict() or {}).get("entries") or []) if snap.exists else []

    rejected: list[str] = []
    has_open = False
    for doc in get_db().collection(PROPOSALS_COLL).where("typology", "==", typology).stream():
        d = doc.to_dict() or {}
        status = d.get("status")
        if status == "proposed":
            has_open = True
        elif status == "rejected":
            lesson = d.get("lesson", "")
            if lesson:
                rejected.append(lesson)

    return approved, rejected, has_open


def is_duplicate(lesson: str, approved: list[str], rejected: list[str]) -> bool:
    # TODO: smarter semantic dedupe (embedding similarity)
    norm = lesson.lower().strip()
    return any(norm == e.lower().strip() for e in (approved + rejected))


def write_proposal(typology: str, lesson: str, supporting_alert_ids: list[str]) -> None:
    doc_id = str(uuid.uuid4())
    get_db().collection(PROPOSALS_COLL).document(doc_id).set({
        "lesson": lesson,
        "status": "proposed",
        "typology": typology,
        "supporting_alert_ids": supporting_alert_ids,
        "proposed_ts": datetime.now(timezone.utc),
        "version": None,  # set when adopted into lessons/{typology}.entries
    })
    logger.info(
        "consolidation: proposal written [typology=%s id=%s lesson=%r]",
        typology, doc_id, lesson,
    )


# Http - Consolidate lesson judge service call
def call_judge_consolidate(
    typology: str, bundle: list[dict], approved: list[str]
) -> LessonResult | None:
    url = os.getenv("JUDGE_SERVICE_URL")
    if not url:
        logger.warning("consolidation: JUDGE_SERVICE_URL not set — skipping typology=%s", typology)
        return None
    payload = {
        "typology": typology,
        "bundle": [
            {
                "alert_id": item["alert_id"],
                "analyst_outcome": item["analyst_outcome"],
                "analyst_rationale": item["analyst_rationale"],
                "agent_outcome": item["agent_outcome"],
                "agent_confidence": item["agent_confidence"],
                "agent_reasoning": item["agent_reasoning"],
                "span_input": item["span_input"],
            }
            for item in bundle
        ],
        "approved_entries": approved,
    }
    try:
        with httpx.Client(timeout=120.0) as client:
            resp = client.post(f"{url}/consolidate", json=payload)
            resp.raise_for_status()
            return LessonResult.model_validate(resp.json())
    except Exception:
        logger.exception("consolidation: judge /consolidate call failed [typology=%s]", typology)
        return None



def run_once() -> None:
    cursor, acquired = acquire_lock()
    if not acquired:
        return

    new_cursor: datetime | None = None
    try:
        from repositories import dispositions as disp_repo
        from repositories import alerts as alert_repo
        from repositories import decisions as dec_repo

        dispositions = [d for d in disp_repo.list_since(cursor) if d.rationale]
        if not dispositions:
            logger.info("consolidation: no actionable dispositions since %s", cursor.isoformat())
            return

        max_noted_at = max(utc(d.noted_at) for d in dispositions)
        logger.info(
            "consolidation: %d dispositions to process max_noted_at=%s",
            len(dispositions), max_noted_at.isoformat(),
        )

        enriched: list[dict] = []
        for disp in dispositions:
            alert = alert_repo.get(disp.alert_id)
            if alert is None:
                logger.warning("consolidation: alert not found [alert_id=%s]", disp.alert_id)
                continue
            decision = dec_repo.get(disp.alert_id)
            enriched.append(enrich(disp, alert, decision))

        if not enriched:
            logger.info("consolidation: all dispositions had missing alerts — advancing cursor")
            new_cursor = max_noted_at
            return

        by_typology: dict[str, list[dict]] = {}
        for item in enriched:
            by_typology.setdefault(item["typology"], []).append(item)

        for typology, bundle in by_typology.items():
            logger.info(
                "consolidation: typology=%s bundle_size=%d alert_ids=%s",
                typology, len(bundle), [i["alert_id"] for i in bundle],
            )
            approved, rejected, has_open = existing_lessons(typology)

            if has_open:
                logger.info(
                    "consolidation: open proposal exists for typology=%s — skipping", typology
                )
                continue

            result = call_judge_consolidate(typology, bundle, approved)
            if result is None:
                continue

            if not result.lesson:
                logger.info("consolidation: no lesson proposed for typology=%s", typology)
                continue

            if is_duplicate(result.lesson, approved, rejected):
                logger.info(
                    "consolidation: duplicate lesson for typology=%s — skipping [lesson=%r]",
                    typology, result.lesson,
                )
                continue

            write_proposal(typology, result.lesson, result.supporting_alert_ids)

        new_cursor = max_noted_at

    except Exception:
        logger.exception("consolidation: run failed — cursor not advanced")
    finally:
        release_lock(new_cursor)


async def scheduler_loop() -> None:
    logger.info("consolidation scheduler starting [interval=%dm]", INTERVAL_MINUTES)
    while True:
        try:
            await asyncio.to_thread(run_once)
        except Exception:
            logger.exception("consolidation: scheduler iteration failed")
        await asyncio.sleep(INTERVAL_MINUTES * 60)
