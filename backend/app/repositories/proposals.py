from db import get_db
from models.drift_signal import DriftSignal
from models.proposal import FixProposal


def list_drift() -> list[DriftSignal]:
    docs = get_db().collection("drift_signals").stream()
    return [DriftSignal.model_validate(d.to_dict()) for d in docs]


def upsert_drift(signal: DriftSignal) -> None:
    doc_id = f"{signal.typology}_{signal.metric}"
    get_db().collection("drift_signals").document(doc_id).set(signal.model_dump())


def get_proposal(proposal_id: str) -> FixProposal | None:
    doc = get_db().collection("proposals").document(proposal_id).get()
    if not doc.exists:
        return None
    return FixProposal.model_validate(doc.to_dict())


def get_proposal_by_typology(typology: str) -> FixProposal | None:
    doc = get_db().collection("proposals").where("typology", "==", typology).get()
    if not doc.exists:
        return None
    return FixProposal.model_validate(doc.to_dict())

def list_proposals() -> list[FixProposal]:
    docs = get_db().collection("proposals").stream()
    proposals = [FixProposal.model_validate(d.to_dict()) for d in docs]
    return sorted(proposals, key=lambda p: p.proposed_at, reverse=True)


def upsert_proposal(proposal: FixProposal) -> None:
    get_db().collection("proposals").document(proposal.id).set(proposal.model_dump())
