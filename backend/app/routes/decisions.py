from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from models.decision import Decision
from repositories import alerts as alert_repo
from repositories import decisions as decision_repo
from agent_client import decide_alert as _call_agent

router = APIRouter()


@router.get("/decisions/{alert_id}")
def get_decision(alert_id: str) -> Decision:
    d = decision_repo.get(alert_id)
    if d is None:
        raise HTTPException(status_code=404, detail="No decision found for this alert")
    return d


@router.post("/decisions/{alert_id}")
async def decide_alert(alert_id: str) -> Decision:
    alert = alert_repo.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    existing = decision_repo.get(alert_id)
    if existing:
        return existing

    result = await _call_agent(alert.model_dump(mode="json"))
    decision = Decision(
        alert_id=result["alert_id"],
        outcome=result["outcome"],
        confidence=result["confidence"],
        reasoning=result["reasoning"],
        mcp_queries=[],
        decided_at=datetime.now(timezone.utc),
    )
    decision_repo.upsert(decision)

    updated = alert.model_copy(update={"status": "decided"})
    alert_repo.upsert(updated)

    return decision
