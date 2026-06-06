import asyncio
import json
import os
import uuid

import httpx
from log import logger
from models.decision import AgentDecision
from utils.parse import get_llm_answer
from utils.mode import is_dev_mode
from utils.mcp import extract_mcp_queries
from utils.pii import redact_alert_for_agent

AGENT_URL = os.getenv("AGENT_URL", "http://localhost:8080")
_ADK_APP = "agent"
_ADK_USER = "system"

remote_app = None


async def startup() -> None:
    global remote_app
    if is_dev_mode():
        logger.info("Dev mode: agent calls routed to %s", AGENT_URL)
        return
    import vertexai
    from vertexai import agent_engines

    vertexai.init(
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"),
    )
    remote_app = agent_engines.get(os.environ["AGENT_ENGINE_RESOURCE_NAME"])
    logger.info("Agent Engine client initialized")


async def shutdown() -> None:
    pass


async def run_agent(message: str) -> tuple[str, str, list]:
    """Run a single message through the local ADK server. Returns (text, session_id, events)."""
    base = f"{AGENT_URL}/apps/{_ADK_APP}/users/{_ADK_USER}"

    async with httpx.AsyncClient(timeout=120.0) as client:
        sess = await client.post(f"{base}/sessions", json={})
        sess.raise_for_status()
        session_id = sess.json()["id"]

        run = await client.post(
            f"{AGENT_URL}/run",
            json={
                "app_name": _ADK_APP,
                "user_id": _ADK_USER,
                "session_id": session_id,
                "new_message": {"role": "user", "parts": [{"text": message}]},
            },
        )
        run.raise_for_status()
        events = run.json()

    for event in reversed(events):
        for part in (event.get("content") or {}).get("parts") or []:
            if part.get("text"):
                return part["text"], session_id, events

    raise RuntimeError("ADK returned no text")


def _call_remote_agent(message: str):
    chunks = remote_app.stream_query(message=message, user_id=_ADK_USER)
    return get_llm_answer(chunks)


async def decide_alert(alert: dict, session_id: str = None) -> dict:
    message = f"Triage this AML alert:\n\n{json.dumps(redact_alert_for_agent(alert), indent=2, default=str)}"

    if is_dev_mode():
        text, session_id, events = await run_agent(message)
    else:
        if remote_app is None:
            raise RuntimeError("agentclient.startup() was not called")
        text = await asyncio.get_running_loop().run_in_executor(
            None, _call_remote_agent, message
        )
        # TODO: capture session_id from remote agent when that becomes available
        session_id = session_id or f"session-{uuid.uuid4().hex[:8]}"
        events = []

    text = text.strip()
    if not text:
        raise RuntimeError(f"Agent returned no text for alert {alert.get('id')}")

    if text.startswith("```"):
        text = text.split("```", 1)[1].removeprefix("json")
        text = text.rsplit("```", 1)[0].strip()

    decision = AgentDecision.model_validate_json(text)
    reasoning_text = " ".join(decision.reasoning)
    mcp_queries = extract_mcp_queries(events, reasoning_text)

    return {
        "alert_id": alert.get("id"),
        "outcome": decision.outcome,
        "confidence": decision.confidence,
        "reasoning": decision.reasoning,
        "mcp_queries": mcp_queries,
        "session_id": session_id,
    }