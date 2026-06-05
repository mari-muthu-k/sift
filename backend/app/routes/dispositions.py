from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
import mock_data
from models.disposition import DispositionRequest, Disposition

router = APIRouter()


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


@router.get("/dispositions")
def list_dispositions(typology: str | None = None) -> list[dict]:
    results = []
    for alert_id, disposition in mock_data.dispositions_by_alert.items():
        alert = mock_data.alerts_by_id.get(alert_id)
        decision = mock_data.decisions_by_alert.get(alert_id)
        if alert is None or decision is None:
            continue
        if typology and alert.typology != typology:
            continue
        results.append({
            "alert_id": alert_id,
            "typology": alert.typology,
            "agent_outcome": decision.outcome,
            "agent_confidence": decision.confidence,
            "analyst_outcome": disposition.analyst_outcome,
            "noted_at": disposition.noted_at.isoformat(),
        })
    return results
