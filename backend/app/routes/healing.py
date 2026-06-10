import asyncio

from fastapi import APIRouter, HTTPException

from log import logger
from models.healing import ApproveBody, RejectBody
from repositories import alerts as alert_repo
from repositories import dispositions as disposition_repo
from repositories import lesson_proposals as proposals_repo
from repositories import lessons as lessons_repo
from services import consolidation

router = APIRouter()

# TODO: gate all mutating endpoints behind an admin check before going to production.

KNOWN_TYPOLOGIES = ("structuring", "layering", "shell_company", "smurfing")


@router.post("/healing/consolidate")
async def trigger_consolidate() -> dict:
    return await asyncio.to_thread(consolidation.run_consolidation)


@router.post("/healing/approve")
def approve_proposal(body: ApproveBody) -> dict:
    if not body.typology or not body.proposal_id:
        raise HTTPException(status_code=400, detail="typology and proposal_id required")
    try:
        version, applied_ts = lessons_repo.approve_proposal(body.typology, body.proposal_id)
    except ValueError as exc:
        msg = str(exc)
        if msg == "not_found":
            raise HTTPException(status_code=404, detail="Proposal not found")
        if msg == "typology_mismatch":
            raise HTTPException(status_code=400, detail="Proposal typology does not match request")
        raise HTTPException(status_code=409, detail="Proposal is not in 'proposed' status")
    logger.info("healing: approved proposal_id=%s typology=%s version=%d", body.proposal_id, body.typology, version)
    return {"version": version, "applied_ts": applied_ts}


@router.post("/healing/reject")
def reject_proposal(body: RejectBody) -> dict:
    if not body.typology or not body.proposal_id:
        raise HTTPException(status_code=400, detail="typology and proposal_id required")
    proposal = proposals_repo.get(body.proposal_id)
    if proposal is None:
        raise HTTPException(status_code=404, detail="Proposal not found")
    if proposal.get("status") != "proposed":
        raise HTTPException(status_code=409, detail="Proposal is not in 'proposed' status")
    if proposal.get("typology") != body.typology:
        raise HTTPException(status_code=400, detail="Proposal typology does not match request")
    proposals_repo.update_status(body.proposal_id, "rejected")
    logger.info("healing: rejected proposal_id=%s typology=%s", body.proposal_id, body.typology)
    return {"ok": True}


@router.get("/healing/typologies")
def list_typologies() -> list[dict]:
    typologies = set(KNOWN_TYPOLOGIES)

    all_lessons = lessons_repo.list_all()
    typologies.update(all_lessons.keys())

    all_proposals = proposals_repo.list_all()
    typologies.update(p["typology"] for p in all_proposals if p.get("typology"))

    proposals_by_typology: dict[str, list] = {}
    for p in all_proposals:
        t = p.get("typology", "")
        if t:
            proposals_by_typology.setdefault(t, []).append(p)

    alert_typology = {a.id: a.typology for a in alert_repo.list()}
    feedback_by_typology: dict[str, int] = {}
    for disp in disposition_repo.list_all():
        t = alert_typology.get(disp.alert_id)
        if t:
            feedback_by_typology[t] = feedback_by_typology.get(t, 0) + 1

    return [
        {
            "typology": t,
            "approved_lesson_count": len([e for e in all_lessons.get(t, []) if isinstance(e, dict)]),
            "open_proposal": any(p.get("status") == "proposed" for p in proposals_by_typology.get(t, [])),
            "feedback_count": feedback_by_typology.get(t, 0),
            "accuracy_baseline": None,
            "accuracy_applied": None,
            "lift": None,
        }
        for t in sorted(typologies)
    ]


@router.get("/healing/proposals")
def list_open_proposals(typology: str) -> list[dict]:
    if not typology:
        raise HTTPException(status_code=400, detail="typology required")
    proposals = proposals_repo.list_by_typology(typology)
    return [
        {
            "proposal_id": p["proposal_id"],
            "lesson": p.get("lesson"),
            "supporting_alert_ids": p.get("supporting_alert_ids") or [],
            "proposed_ts": p.get("proposed_ts"),
        }
        for p in proposals
        if p.get("status") == "proposed"
    ]


@router.get("/healing/lessons")
def list_lessons(typology: str) -> list[dict]:
    if not typology:
        raise HTTPException(status_code=400, detail="typology required")
    return [
        {
            "version": e.get("version"),
            "lesson": e.get("lesson"),
            "applied_ts": e.get("applied_ts"),
            "supporting_alert_ids": e.get("supporting_alert_ids") or [],
        }
        for e in lessons_repo.get_entries(typology)
    ]
