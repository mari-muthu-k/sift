from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app import mock_data
from app.models import Disposition

router = APIRouter()


class DispositionRequest(BaseModel):
    outcome: str


@router.post("/dispositions/{alert_id}")
def record_disposition(alert_id: str, body: DispositionRequest) -> Disposition:
    decision = mock_data.decisions_by_alert.get(alert_id)
    if decision is None or decision.outcome != "route_to_analyst":
        raise HTTPException(status_code=400, detail="Alert was not routed to analyst")

    d = Disposition(
        alert_id=alert_id,
        analyst_outcome=body.outcome,
        noted_at=datetime.now(timezone.utc),
    )
    mock_data.dispositions_by_alert[alert_id] = d
    return d
