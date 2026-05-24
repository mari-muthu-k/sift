from fastapi import APIRouter, HTTPException
from app import mock_data
from app.models import Alert

router = APIRouter()


@router.get("/alerts")
def list_alerts(status: str | None = None, typology: str | None = None) -> list[Alert]:
    result = list(mock_data.alerts_by_id.values())
    if status:
        result = [a for a in result if a.status == status]
    if typology:
        result = [a for a in result if a.typology == typology]
    result.sort(key=lambda a: a.raised_at, reverse=True)
    return result


@router.get("/alerts/{alert_id}")
def get_alert(alert_id: str) -> dict:
    alert = mock_data.alerts_by_id.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    out = alert.model_dump()
    decision = mock_data.decisions_by_alert.get(alert_id)
    if decision:
        out["decision"] = decision.model_dump()
    disposition = mock_data.dispositions_by_alert.get(alert_id)
    if disposition:
        out["disposition"] = disposition.model_dump()
    return out
