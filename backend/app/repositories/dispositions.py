from datetime import datetime
from db import get_db
from models.disposition import Disposition


def get(alert_id: str) -> Disposition | None:
    doc = get_db().collection("dispositions").document(alert_id).get()
    if not doc.exists:
        return None
    return Disposition.model_validate(doc.to_dict())


def list_all() -> list[Disposition]:
    docs = get_db().collection("dispositions").stream()
    return [Disposition.model_validate(d.to_dict()) for d in docs]


def list_since(cursor: datetime) -> list[Disposition]:
    docs = get_db().collection("dispositions").where("noted_at", ">", cursor).stream()
    return [Disposition.model_validate(d.to_dict()) for d in docs]


def upsert(disposition: Disposition) -> None:
    get_db().collection("dispositions").document(disposition.alert_id).set(disposition.model_dump())
