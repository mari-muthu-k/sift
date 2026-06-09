import uuid
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel
from models.alert import Alert
from models.decision import Decision
from repositories import alerts as alert_repo
from repositories import decisions as decision_repo
from agent_client import decide_alert as _call_agent
from judge_client import call_judge
from phoenix_client import annotate_reasoning_quality, bg_eval_outcome, bg_judge_eval_outcome, bg_judge_reasoning_quality
from utils.eval import compute_eval_outcome

router = APIRouter()


class AnnotateRequest(BaseModel):
    reasoning_quality: Literal["strong", "weak", "insufficient_evidence"]


@router.get("/decisions")
def list_decisions() -> list[Decision]:
    return decision_repo.list_all()


@router.get("/decisions/{alert_id}")
def get_decision(alert_id: str) -> Decision:
    d = decision_repo.get(alert_id)
    if d is None:
        raise HTTPException(status_code=404, detail="No decision found for this alert")
    return d


@router.post("/decisions/{alert_id}")
async def decide_alert(alert_id: str, background: BackgroundTasks) -> Decision:
    alert = alert_repo.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    existing = decision_repo.get(alert_id)
    if existing:
        return existing

    decision_id = str(uuid.uuid4())
    alert_payload = {**alert.model_dump(mode="json"), "decision_id": decision_id}
    result = await _call_agent(alert_payload)
    decision = Decision(
        alert_id=result["alert_id"],
        outcome=result["outcome"],
        confidence=result["confidence"],
        reasoning=result["reasoning"],
        mcp_queries=[],
        decided_at=datetime.now(timezone.utc),
        decision_id=decision_id,
        parent_span_id=result.get("parent_span_id"),
        call_llm_span_id=result.get("call_llm_span_id"),
    )
    decision_repo.upsert(decision)

    updated = alert.model_copy(update={"status": "decided"})
    alert_repo.upsert(updated)

    background.add_task(_bg_judge, alert, decision)
    return decision


async def _bg_judge(alert: Alert, decision: Decision) -> None:
    """Call the judge service and write both verdict annotations onto the call_llm span."""
    import asyncio
    verdict = await call_judge(alert, decision)
    if verdict is None or not decision.decision_id:
        return
    rationale = verdict.get("rationale", "")
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, bg_judge_eval_outcome, decision.decision_id, verdict["eval_outcome"], rationale, decision.call_llm_span_id)
    loop.run_in_executor(None, bg_judge_reasoning_quality, decision.decision_id, verdict["reasoning_quality"], rationale, decision.call_llm_span_id)


# Used by analyst to annotate certain spans while overriding
@router.post("/decisions/{alert_id}/annotate")
async def annotate_decision(alert_id: str, body: AnnotateRequest) -> dict:
    decision = decision_repo.get(alert_id)
    if decision is None:
        raise HTTPException(status_code=404, detail="Decision not found")
    if not decision.decision_id:
        raise HTTPException(status_code=422, detail="No decision_id stored — cannot annotate")

    await annotate_reasoning_quality(decision.decision_id, body.reasoning_quality, decision.call_llm_span_id)
    return {"annotated": True}
