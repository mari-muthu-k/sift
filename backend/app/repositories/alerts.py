from db import get_db
from models.alert import Alert


def get(alert_id: str) -> Alert | None:
    doc = get_db().collection("alerts").document(alert_id).get()
    if not doc.exists:
        return None
    return Alert.model_validate(doc.to_dict())


def list(status: str | None = None, typology: str | None = None) -> list[Alert]:
    col = get_db().collection("alerts")
    # one Firestore filter max; production enforces composite indexes for more
    if status:
        docs = col.where("status", "==", status).stream()
    elif typology:
        docs = col.where("typology", "==", typology).stream()
    else:
        docs = col.stream()

    alerts = [Alert.model_validate(d.to_dict()) for d in docs]

    if status and typology:
        alerts = [a for a in alerts if a.typology == typology]

    alerts.sort(key=lambda a: a.raised_at, reverse=True)
    return alerts


def upsert(alert: Alert) -> None:
    get_db().collection("alerts").document(alert.id).set(alert.model_dump())
