import asyncio
import json
import os
from log import logger
from models.decision import AgentDecision

_remote_app = None


async def startup() -> None:
    global _remote_app
    import vertexai
    from vertexai.preview import reasoning_engines

    project = os.environ["GOOGLE_CLOUD_PROJECT"]
    location = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    resource_name = os.environ["AGENT_ENGINE_RESOURCE_NAME"]

    vertexai.init(project=project, location=location)
    _remote_app = reasoning_engines.ReasoningEngine(resource_name)
    logger.info("Agent Engine client initialized: %s", resource_name)


async def shutdown() -> None:
    pass


def _require_app():
    if _remote_app is None:
        raise RuntimeError("agentclient.startup() was not called")
    return _remote_app


async def decide_alert(alert: dict) -> dict:
    app = _require_app()
    alert_text = json.dumps(alert, indent=2, default=str)

    events = await asyncio.get_running_loop().run_in_executor(
        None,
        lambda: app.query(user_id="system", message=f"Triage this AML alert:\n\n{alert_text}"),
    )

    agent_text = None
    for event in reversed(events):
        for part in (event.get("content") or {}).get("parts") or []:
            text = part.get("text", "").strip()
            if text:
                agent_text = text
                break
        if agent_text:
            break

    if agent_text is None:
        raise RuntimeError(f"Agent Engine returned no text for alert {alert.get('id')}")

    decision = AgentDecision.model_validate_json(agent_text)
    return {
        "alert_id": alert["id"],
        "outcome": decision.outcome,
        "confidence": decision.confidence,
        "reasoning": decision.reasoning,
        "mcp_queries": [],
        "session_id": None,
    }
