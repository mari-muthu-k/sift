from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, HTTPException
from models.disposition import DispositionRequest, Disposition
from repositories import alerts as alert_repo
from repositories import decisions as decision_repo
from repositories import dispositions as disposition_repo
from phoenix_client import bg_eval_outcome, bg_rationale
from utils.eval import compute_eval_outcome

router = APIRouter()


@router.post("/dispositions/{alert_id}")
def record_disposition(
    alert_id: str, body: DispositionRequest, background: BackgroundTasks
) -> Disposition:
    decision = decision_repo.get(alert_id)
    if decision is None:
        raise HTTPException(status_code=400, detail="No decision found for this alert")

    d = Disposition(
        alert_id=alert_id,
        analyst_outcome=body.outcome,
        noted_at=datetime.now(timezone.utc),
        rationale=body.rationale,
    )
    disposition_repo.upsert(d)

    if decision.decision_id:
        if body.rationale:
            background.add_task(bg_rationale, decision.decision_id, body.rationale, decision.call_llm_span_id)

        # recompute eval_outcome from human truth — only for auto-decided outcomes
        # route_to_analyst stays deferred; the agent correctly deferred
        if decision.outcome in ("auto_clear", "auto_escalate"):
            is_laundering = body.outcome == "escalated"
            label = compute_eval_outcome(decision.outcome, is_laundering)
            background.add_task(bg_eval_outcome, decision.decision_id, label, decision.call_llm_span_id)

    return d


@router.get("/dispositions/list")
def list_dispositions_raw() -> list[Disposition]:
    return disposition_repo.list_all()


@router.get("/dispositions")
def list_dispositions(typology: str | None = None) -> list[dict]:
    dispositions = disposition_repo.list_all()
    results = []
    for disposition in dispositions:
        alert = alert_repo.get(disposition.alert_id)
        decision = decision_repo.get(disposition.alert_id)
        if alert is None or decision is None:
            continue
        if typology and alert.typology != typology:
            continue
        results.append({
            "alert_id": disposition.alert_id,
            "typology": alert.typology,
            "agent_outcome": decision.outcome,
            "agent_confidence": decision.confidence,
            "analyst_outcome": disposition.analyst_outcome,
            "noted_at": disposition.noted_at.isoformat(),
        })
    return results
