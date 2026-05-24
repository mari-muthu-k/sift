from fastapi import APIRouter, HTTPException
from app import mock_data
from app.models import DriftSignal, FixProposal

router = APIRouter()


@router.get("/healing/drift")
def list_drift() -> list[DriftSignal]:
    return mock_data.drift_signals


@router.get("/healing/proposals")
def list_proposals() -> list[FixProposal]:
    return sorted(mock_data.fix_proposals, key=lambda p: p.proposed_at, reverse=True)


@router.post("/healing/proposals/{proposal_id}/adopt")
def adopt_proposal(proposal_id: str) -> FixProposal:
    p = mock_data.fix_proposals_by_id.get(proposal_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    updated = p.model_copy(update={"status": "adopted"})
    mock_data.fix_proposals_by_id[proposal_id] = updated
    for i, fp in enumerate(mock_data.fix_proposals):
        if fp.id == proposal_id:
            mock_data.fix_proposals[i] = updated
            break
    return updated


@router.post("/healing/proposals/{proposal_id}/reject")
def reject_proposal(proposal_id: str) -> FixProposal:
    p = mock_data.fix_proposals_by_id.get(proposal_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    updated = p.model_copy(update={"status": "rejected"})
    mock_data.fix_proposals_by_id[proposal_id] = updated
    for i, fp in enumerate(mock_data.fix_proposals):
        if fp.id == proposal_id:
            mock_data.fix_proposals[i] = updated
            break
    return updated
