from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from models.disposition import DispositionRequest, Disposition
from repositories import alerts as alert_repo
from repositories import decisions as decision_repo
from repositories import dispositions as disposition_repo

router = APIRouter()


@router.post("/dispositions/{alert_id}")
def record_disposition(alert_id: str, body: DispositionRequest) -> Disposition:
    decision = decision_repo.get(alert_id)
    if decision is None:
        raise HTTPException(status_code=400, detail="No decision found for this alert")

    d = Disposition(
        alert_id=alert_id,
        analyst_outcome=body.outcome,
        noted_at=datetime.now(timezone.utc),
    )
    disposition_repo.upsert(d)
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
