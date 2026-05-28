import json
import os

from google.adk.agents.llm_agent import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from .tools import check_sanctions, get_customer_baseline, assess_counterparty_risk, analyze_pattern
from .prompts import SYSTEM_PROMPT, ADAPTIVE_PROMPT_BLOCK
from .instrumentation import setup_tracing
from models.decision import AgentDecision
from log import logger

_tracing_setup = False
if not _tracing_setup:
    setup_tracing(deployed=os.getenv("SIFT_DEPLOYED", "false").lower() == "true")
    _tracing_setup = True

try :
    _agent = Agent(
    model="gemini-2.5-flash",
    name="sift_aml_triage",
    instruction=SYSTEM_PROMPT + "\n\n" + ADAPTIVE_PROMPT_BLOCK,
    tools=[check_sanctions, get_customer_baseline, assess_counterparty_risk, analyze_pattern],
    output_schema=AgentDecision,
    )
    logger.info("Agent initialized successfully")
except Exception as e:
    logger.error(f"Failed to initialize Agent: {e}")
    raise RuntimeError(f"Failed to initialize Agent: {e}")

async def decide_alert(alert: dict) -> dict:
    session_service = InMemorySessionService()
    runner = Runner(
        agent=_agent,
        app_name="sift_aml_triage",
        session_service=session_service,
    )
    session = await session_service.create_session(
        app_name="sift_aml_triage",
        user_id="system",
    )

    alert_json = json.dumps(alert, indent=2, default=str)
    message = types.Content(
        role="user",
        parts=[types.Part(text=f"Triage this AML alert:\n\n{alert_json}")],
    )

    raw_json = None
    async for event in runner.run_async(
        user_id="system",
        session_id=session.id,
        new_message=message,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            raw_json = event.content.parts[0].text
            break

    if raw_json is None:
        raise RuntimeError("Agent produced no final response")

    decision = AgentDecision.model_validate_json(raw_json)
    return {
        "alert_id": alert["id"],
        "outcome": decision.outcome,
        "confidence": decision.confidence,
        "reasoning": decision.reasoning,
        "mcp_queries": [],
    }
