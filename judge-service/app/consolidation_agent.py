import logging

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part

from .models import ConsolidateRequest, ConsolidationOutput

logger = logging.getLogger(__name__)

MODEL = "gemini-2.5-pro"
OUTPUT_KEY = "consolidation_result"

INSTRUCTION = (
    "You are a senior AML compliance analyst reviewing cases where the triage agent "
    "made incorrect decisions on a specific typology. "
    "Your task: identify ONE short imperative rule (15 words or fewer) that would have "
    "led the agent to the correct decision on the cases provided. "
    "The rule must be grounded in at least one specific case in the batch — "
    "cite the alert_id(s) that support it in supporting_alert_ids. "
    "Do not propose a rule that duplicates or restates an approved lesson already listed. "
    "If the cases do not support a clear, generalizable rule, set lesson to null. "
    "Write the rule as an imperative starting with a verb, e.g. "
    "'Escalate when customer has prior structuring flags within 90 days.' "
    "Output confidence as high (rule is unambiguous and well-supported), "
    "medium (plausible but based on limited cases), or low (speculative)."
)

agent = Agent(
    name="lesson_consolidation_judge",
    model=MODEL,
    tools=[],
    output_schema=ConsolidationOutput,
    output_key=OUTPUT_KEY,
    instruction=INSTRUCTION,
)


def build_prompt(req: ConsolidateRequest) -> str:
    approved_text = (
        "\n".join(f"- {e}" for e in req.approved_entries)
        if req.approved_entries
        else "(none)"
    )
    cases: list[str] = []
    for item in req.bundle:
        reasoning = (
            "; ".join(item.agent_reasoning[:3]) if item.agent_reasoning else "(unavailable)"
        )
        case = (
            f"Alert {item.alert_id}:\n"
            f"  Agent decision: {item.agent_outcome} (confidence {item.agent_confidence})\n"
            f"  Agent reasoning: {reasoning}\n"
            f"  Analyst outcome: {item.analyst_outcome}\n"
            f"  Analyst rationale: {item.analyst_rationale}"
        )
        if item.span_input:
            case += f"\n  Alert data: {item.span_input[:400]}"
        cases.append(case)

    return (
        f"Typology under review: {req.typology}\n\n"
        f"Approved lessons already in effect (do not duplicate):\n{approved_text}\n\n"
        "Cases where the analyst disagreed with the agent:\n"
        + "\n\n".join(cases)
    )


async def run(req: ConsolidateRequest) -> ConsolidationOutput:
    prompt = build_prompt(req)
    session_service = InMemorySessionService()
    runner = Runner(
        agent=agent, app_name="consolidation_judge", session_service=session_service
    )
    session = await session_service.create_session(
        app_name="lesson_consolidation_judge", user_id="svc"
    )

    try:
        async for _ in runner.run_async(
            user_id="svc",
            session_id=session.id,
            new_message=Content(role="user", parts=[Part(text=prompt)]),
        ):
            pass
    except Exception as exc:
        logger.error("consolidation agent run failed: %s", exc)

    updated = await session_service.get_session(
        app_name="consolidation_judge", user_id="svc", session_id=session.id
    )
    state = (updated.state if updated else {}) or {}
    raw = state.get(OUTPUT_KEY) or {}

    try:
        if isinstance(raw, dict) and raw:
            return ConsolidationOutput(**raw)
    except Exception:
        pass

    return ConsolidationOutput()
