from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
import mock_data
from models.decision import Decision
from aml_agent.agent import decide_alert as _call_agent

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

    result = await _call_agent(alert.model_dump(mode="json"))
    decision = Decision(
        alert_id=result["alert_id"],
        outcome=result["outcome"],
        confidence=result["confidence"],
        reasoning=result["reasoning"],
        mcp_queries=[],  # mcp_queries will be populated when the Arize MCP layer is wired in
        decided_at=datetime.now(timezone.utc),
    )
    mock_data.decisions_by_alert[alert_id] = decision

    updated = alert.model_copy(update={"status": "decided"})
    mock_data.alerts_by_id[alert_id] = updated
    for i, a in enumerate(mock_data.alerts):
        if a.id == alert_id:
            mock_data.alerts[i] = updated
            break

    return decision
