import logging

from fastapi import FastAPI

from . import agent, consolidation_agent
from .models import JudgeRequest, JudgeResponse, ConsolidateRequest, ConsolidateResponse, ConsolidationOutput
from .utils import eval as ev
from contextlib import asynccontextmanager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Sift Judge Application is starting...")
    yield
    logger.info("Sift Judge Application is shutting down...")

app = FastAPI(title="Sift Judge API", 
                version="1.0.0",
                openapi_url="",
                root_path="/api/v1",
                lifespan=lifespan)

@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/consolidate", response_model=ConsolidateResponse)
async def consolidate(req: ConsolidateRequest) -> ConsolidateResponse:
    try:
        result = await consolidation_agent.run(req)
    except Exception as exc:
        logger.error("consolidation agent failed: %s", exc)
        result = ConsolidationOutput()
    return ConsolidateResponse(
        lesson=result.lesson,
        supporting_alert_ids=result.supporting_alert_ids,
        confidence=result.confidence,
    )


@app.post("/judge", response_model=JudgeResponse)
async def judge(req: JudgeRequest) -> JudgeResponse:
    ratio = req.alert.amount / max(req.alert.customer_baseline_avg, 1.0)

    try:
        result = await agent.run(req.alert.model_dump(), req.decision.model_dump(), ratio)
    except Exception as exc:
        logger.error("judge agent failed: %s", exc)
        result = {
            "gt": {"positives": 0, "n": 0, "laundering_rate": 0.5, "tier": "lookup_failed", "exact": False},
            "reasoning_quality": "insufficient_evidence",
            "rationale": "evaluation unavailable",
        }
    
    # Ground truth
    gt = result["gt"]
    expected = ev.expected_outcome(gt["laundering_rate"])
    outcome = ev.eval_outcome(req.decision.outcome, expected)

    tier = gt.get("tier", "unknown")
    n = gt.get("n", 0)
    rate = gt.get("laundering_rate", 0.5)
    basis = f"tier={tier}, n={n}, laundering_rate={rate:.2f}"

    return JudgeResponse(
        eval_outcome=outcome,
        reasoning_quality=result["reasoning_quality"],
        expected_outcome=expected,
        ground_truth_basis=basis,
        rationale=result["rationale"],
    )
