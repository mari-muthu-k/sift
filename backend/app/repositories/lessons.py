from datetime import datetime, timezone

from db import get_db
from google.cloud.firestore import transactional

LESSON_COLLECTION = "lessons"


def get_rules(typology: str) -> list[str]:
    """Flat lesson strings — read by agent_client.fetch_lessons for injection."""
    snap = get_db().collection(LESSON_COLLECTION).document(typology).get()
    if not snap.exists:
        return []
    return (snap.to_dict() or {}).get("rules") or []


def get_lesson_strings(typology: str) -> list[str]:
    """Lesson strings extracted from entries — used for dedup in consolidation."""
    snap = get_db().collection(LESSON_COLLECTION).document(typology).get()
    if not snap.exists:
        return []
    entries = (snap.to_dict() or {}).get("entries") or []
    return [e["lesson"] if isinstance(e, dict) else e for e in entries if e]


def get_entries(typology: str) -> list[dict]:
    """Approved lesson entries sorted newest-first — used by the UI."""
    snap = get_db().collection(LESSON_COLLECTION).document(typology).get()
    if not snap.exists:
        return []
    entries = (snap.to_dict() or {}).get("entries") or []
    approved = [e for e in entries if isinstance(e, dict) and e.get("status") == "approved"]
    return sorted(approved, key=lambda e: e.get("version", 0), reverse=True)


def list_all() -> dict[str, list]:
    """Returns {typology: entries_list} for all docs in the lessons collection."""
    return {
        doc.id: (doc.to_dict() or {}).get("entries") or []
        for doc in get_db().collection(LESSON_COLLECTION).stream()
    }


def approve_proposal(typology: str, proposal_id: str) -> tuple[int, str]:
    """
    Atomically approve a lesson proposal.
    Raises ValueError("not_found" | "wrong_status" | "typology_mismatch") on bad state.
    Returns (version, applied_ts).
    """
    db = get_db()
    return _approve_tx(
        db.transaction(),
        db.collection("lesson_proposals").document(proposal_id),
        db.collection(LESSON_COLLECTION).document(typology),
        typology,
    )


@transactional
def _approve_tx(transaction, proposal_ref, lessons_ref, typology: str):
    p_snap = proposal_ref.get(transaction=transaction)
    if not p_snap.exists:
        raise ValueError("not_found")
    p = p_snap.to_dict() or {}
    if p.get("status") != "proposed":
        raise ValueError("wrong_status")
    if p.get("typology") != typology:
        raise ValueError("typology_mismatch")

    l_snap = lessons_ref.get(transaction=transaction)
    entries = ((l_snap.to_dict() or {}).get("entries") or []) if l_snap.exists else []

    next_version = max((e.get("version", 0) for e in entries if isinstance(e, dict)), default=0) + 1
    applied_ts = datetime.now(timezone.utc).isoformat()

    new_entries = entries + [{
        "version": next_version,
        "lesson": p["lesson"],
        "applied_ts": applied_ts,
        "supporting_alert_ids": p.get("supporting_alert_ids") or [],
        "status": "approved",
    }]

    transaction.set(lessons_ref, {
        "entries": new_entries,
        "rules": [e["lesson"] if isinstance(e, dict) else e for e in new_entries],
    })
    transaction.update(proposal_ref, {"status": "approved", "version": next_version})

    return next_version, applied_ts
