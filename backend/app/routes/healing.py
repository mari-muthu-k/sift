from fastapi import APIRouter, HTTPException
from models.drift_signal import DriftSignal
from models.proposal import FixProposal
from repositories import proposals as proposal_repo

router = APIRouter()


@router.get("/healing/drift")
def list_drift() -> list[DriftSignal]:
    return proposal_repo.list_drift()


@router.get("/healing/proposals")
def list_proposals() -> list[FixProposal]:
    return proposal_repo.list_proposals()


@router.post("/healing/proposals/{proposal_id}/{action}") # action is "adopt" or "reject"
def handle_proposal_action(proposal_id: str, action: str) -> FixProposal:
    if action not in ("adopt", "reject"):
        raise HTTPException(status_code=400, detail="Invalid action")
    
    p = proposal_repo.get_proposal(proposal_id)
    if p is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    updated = p.model_copy(update={"status": action})
    proposal_repo.upsert_proposal(updated)
    return updated