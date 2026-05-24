import asyncio
from fastapi import APIRouter, HTTPException
import mock_data
from services.decisions import _make_decision
from models.decision import Decision

router = APIRouter()

@router.get("/decisions/{alert_id}")
def get_decision(alert_id: str) -> Decision:
    d = mock_data.decisions_by_alert.get(alert_id)
    if d is None:
        raise HTTPException(status_code=404, detail="No decision found for this alert")
    return d


@router.post("/decisions/{alert_id}")
async def decide_alert(alert_id: str) -> Decision:
    alert = mock_data.alerts_by_id.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    existing = mock_data.decisions_by_alert.get(alert_id)
    if existing:
        return existing

    await asyncio.sleep(0.4)  # slight delay so the UI can show the agent "thinking"

    decision = _make_decision(alert)
    mock_data.decisions_by_alert[alert_id] = decision

    updated = alert.model_copy(update={"status": "decided"})
    mock_data.alerts_by_id[alert_id] = updated
    for i, a in enumerate(mock_data.alerts):
        if a.id == alert_id:
            mock_data.alerts[i] = updated
            break

    return decision
