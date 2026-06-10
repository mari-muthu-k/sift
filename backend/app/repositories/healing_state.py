from datetime import datetime, timedelta, timezone

from db import get_db
from log import logger
from utils.time import utc


def get_doc_reference():
    return get_db().collection("healing_state").document("consolidation")


def acquire_lock(first_run_window_hours: int = 24, lock_stale_seconds: int = 300) -> tuple[datetime | None, bool]:
    ref = get_doc_reference()
    now = datetime.now(timezone.utc)
    snap = ref.get()
    data = (snap.to_dict() or {}) if snap.exists else {}

    if data.get("running"):
        lock_ts = data.get("lock_ts")
        if lock_ts is not None:
            if isinstance(lock_ts, str):
                lock_ts = datetime.fromisoformat(lock_ts)
            age = (now - utc(lock_ts)).total_seconds()
            if age < lock_stale_seconds:
                logger.info("healing_state: lock held (age=%.0fs) — skipping", age)
                return None, False
            logger.warning("healing_state: stale lock (age=%.0fs) — taking over", age)

    raw = data.get("cursor")
    if raw is None:
        cursor = now - timedelta(hours=first_run_window_hours)
    elif isinstance(raw, str):
        cursor = utc(datetime.fromisoformat(raw))
    else:
        cursor = utc(raw)

    ref.set({"running": True, "lock_ts": now, "cursor": cursor})
    logger.info("healing_state: lock acquired cursor=%s", cursor.isoformat())
    return cursor, True


def release_lock(new_cursor: datetime | None) -> None:
    update: dict = {"running": False}
    if new_cursor is not None:
        update["cursor"] = new_cursor
    try:
        get_doc_reference().update(update)
        logger.info(
            "healing_state: lock released cursor=%s",
            new_cursor.isoformat() if new_cursor else "(unchanged)",
        )
    except Exception:
        logger.exception("healing_state: lock release failed")
