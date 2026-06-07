from fastapi import APIRouter, HTTPException
from models.alert import Alert
from repositories import alerts as alert_repo
from repositories import decisions as decision_repo
from repositories import dispositions as disposition_repo

router = APIRouter()


@router.get("/alerts")
def list_alerts(status: str | None = None, typology: str | None = None) -> list[Alert]:
    return alert_repo.list(status=status, typology=typology)


@router.get("/alerts/{alert_id}")
def get_alert(alert_id: str) -> dict:
    alert = alert_repo.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    out = alert.model_dump()
    decision = decision_repo.get(alert_id)
    if decision:
        out["decision"] = decision.model_dump()
    disposition = disposition_repo.get(alert_id)
    if disposition:
        out["disposition"] = disposition.model_dump()
    return out
