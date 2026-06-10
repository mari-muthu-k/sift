import uuid
from datetime import datetime, timezone

from db import get_db

LP_COLLECTION = "lesson_proposals"


def get(proposal_id: str) -> dict | None:
    doc = get_db().collection(LP_COLLECTION).document(proposal_id).get()
    if not doc.exists:
        return None
    return {"proposal_id": doc.id, **doc.to_dict()}


def list_by_typology(typology: str) -> list[dict]:
    docs = get_db().collection(LP_COLLECTION).where("typology", "==", typology).stream()
    return [{"proposal_id": d.id, **d.to_dict()} for d in docs]


def list_all() -> list[dict]:
    docs = get_db().collection(LP_COLLECTION).stream()
    return [{"proposal_id": d.id, **d.to_dict()} for d in docs]


def create(typology: str, lesson: str, supporting_alert_ids: list[str]) -> str:
    doc_id = str(uuid.uuid4())
    get_db().collection(LP_COLLECTION).document(doc_id).set({
        "lesson": lesson,
        "status": "proposed",
        "typology": typology,
        "supporting_alert_ids": supporting_alert_ids,
        "proposed_ts": datetime.now(timezone.utc),
        "version": None,
    })
    return doc_id


def update_status(proposal_id: str, status: str, version: int | None = None) -> None:
    update: dict = {"status": status}
    if version is not None:
        update["version"] = version
    get_db().collection(LP_COLLECTION).document(proposal_id).update(update)
