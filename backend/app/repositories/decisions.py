from db import get_db
from models.decision import Decision


def get(alert_id: str) -> Decision | None:
    doc = get_db().collection("decisions").document(alert_id).get()
    if not doc.exists:
        return None
    return Decision.model_validate(doc.to_dict())


def list_all() -> list[Decision]:
    docs = get_db().collection("decisions").stream()
    return [Decision.model_validate(d.to_dict()) for d in docs]


def upsert(decision: Decision) -> None:
    get_db().collection("decisions").document(decision.alert_id).set(decision.model_dump())
