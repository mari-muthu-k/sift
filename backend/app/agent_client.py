import asyncio
import json
import os
import uuid

import httpx
from db import get_db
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


def fetch_lessons(typology: str) -> str:
    # Read learned rules for typology from Firestore, stored by Phoenix cronjob.
    try:
        doc = get_db().collection("lessons").document(typology).get()
        if not doc.exists:
            return ""
        rules = doc.to_dict().get("rules") or []
        return "\n".join(f"- {r}" for r in rules)
    except Exception:
        logger.exception(
            "Failed to fetch lessons [typology=%s]; proceeding with empty prompt_change", typology
        )
        return ""


def extract_span_ids(events: list) -> dict:
    """Collect the last parent_span_id and call_llm_span_id written to session state.

    The after_model_callback in the agent writes these into the session state
    delta on each LLM turn; the final values (last turn wins) are what we want.
    ADK serialises EventActions with camelCase aliases, so we check both forms.
    """
    span_ids: dict = {}
    for event in events:
        actions = event.get("actions") or {}
        delta = actions.get("stateDelta") or actions.get("state_delta") or {}
        for key in ("parent_span_id", "call_llm_span_id"):
            if key in delta:
                span_ids[key] = delta[key]
    return span_ids


async def run_agent(message: str) -> tuple[str, str, list, dict]:
    """Run a single message through the local ADK server. Returns (text, session_id, events, span_ids)."""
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

    span_ids = extract_span_ids(events)

    for event in reversed(events):
        for part in (event.get("content") or {}).get("parts") or []:
            if part.get("text"):
                return part["text"], session_id, events, span_ids

    raise RuntimeError("ADK returned no text")


def _call_remote_agent(message: str):
    chunks = remote_app.stream_query(message=message, user_id=_ADK_USER)
    return get_llm_answer(chunks)


async def decide_alert(alert: dict) -> dict:
    typology = alert.get("typology", "")
    lessons = fetch_lessons(typology) if typology else ""

    redacted = redact_alert_for_agent(alert)
    redacted["prompt_change"] = lessons  # "" means no active lessons for this typology

    message = f"Triage this AML alert:\n\n{json.dumps(redacted, indent=2, default=str)}"

    if is_dev_mode():
        text, session_id, events, span_ids = await run_agent(message)
    else:
        if remote_app is None:
            raise RuntimeError("agentclient.startup() was not called")
        text = await asyncio.get_running_loop().run_in_executor(
            None, _call_remote_agent, message
        )
        # TODO: capture session_id from remote agent when that becomes available
        session_id = f"session-{uuid.uuid4().hex[:8]}"
        events = []
        span_ids = {}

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
        "parent_span_id": span_ids.get("parent_span_id"),
        "call_llm_span_id": span_ids.get("call_llm_span_id"),
    }