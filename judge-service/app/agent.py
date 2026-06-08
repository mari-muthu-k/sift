import json
import logging
from typing import Any

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import ToolContext
from google.genai.types import Content, Part

from . import bq
from .models import FormatterOutput

logger = logging.getLogger(__name__)

MODEL = "gemini-2.5-flash"
_GT_KEY = "gt_result"
_OUTPUT_KEY = "judge_result"

_INSTRUCTION = (
    "You evaluate the reasoning quality of an AML triage agent's decision. "
    "First call lookup_ground_truth with the typology, country, and ratio from the user message. "
    "Then grade reasoning_quality using this rubric:\n"
    "- strong: names the decisive signals (baseline ratio, typology pattern, "
    "counterparty risk/country), internally consistent; MCP queries used rather than decorative.\n"
    "- weak: defensible conclusion but thin, partly inconsistent, or skips a salient available signal.\n"
    "- insufficient_evidence: does not support the stated outcome, or agent skipped key signals.\n"
    "Grade quality independently of whether the decision was correct. "
    "Write a 1-3 sentence rationale."
)


def lookup_ground_truth(
    typology: str,
    country: str,
    ratio: float,
    tool_context: ToolContext,
) -> dict:
    """Look up comparable labeled cases from BigQuery to establish ground truth."""
    result = bq.lookup(typology, country, ratio)
    tool_context.state[_GT_KEY] = result
    return result


# Module-level — shared across requests; ADK agents are stateless (state lives in sessions).
_agent = Agent(
    name="judge",
    model=MODEL,
    tools=[lookup_ground_truth],
    output_schema=FormatterOutput,
    output_key=_OUTPUT_KEY,
    instruction=_INSTRUCTION,
)


async def run(alert: dict, decision: dict, ratio: float) -> dict[str, Any]:
    prompt = (
        f"Alert: {json.dumps(alert)}\n"
        f"Ratio (amount / max(customer_baseline_avg, 1)): {ratio:.4f}\n"
        f"Decision to evaluate: {json.dumps(decision)}"
    )

    session_service = InMemorySessionService()
    runner = Runner(agent=_agent, app_name="judge", session_service=session_service)
    session = await session_service.create_session(app_name="judge", user_id="svc")

    try:
        async for _ in runner.run_async(
            user_id="svc",
            session_id=session.id,
            new_message=Content(role="user", parts=[Part(text=prompt)]),
        ):
            pass
    except Exception as exc:
        logger.error("judge agent run failed: %s", exc)

    updated = await session_service.get_session(
        app_name="judge", user_id="svc", session_id=session.id
    )
    state = ((updated.state if updated else {}) or {})

    # ground truth
    gt = state.get(_GT_KEY) or {
        "positives": 0, "n": 0, "laundering_rate": 0.5,
        "tier": "lookup_failed", "exact": False,
    }
    raw = state.get(_OUTPUT_KEY) or {}

    rq = "insufficient_evidence"
    rationale = "evaluation unavailable"
    try:
        if isinstance(raw, dict) and raw:
            fd = FormatterOutput(**raw)
            rq = fd.reasoning_quality
            rationale = fd.rationale
    except Exception:
        pass

    return {"gt": gt, "reasoning_quality": rq, "rationale": rationale}
