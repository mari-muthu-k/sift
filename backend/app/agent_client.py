import asyncio
import json
import os
import uuid
from log import logger
from models.decision import AgentDecision
from vertexai.agent_engines import AgentEngine
from utils.parse import get_llm_answer

remote_app: AgentEngine = None


async def startup() -> None:
    global remote_app
    import vertexai
    from vertexai import agent_engines

    vertexai.init(
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
    )
    remote_app = agent_engines.get(os.environ["AGENT_ENGINE_RESOURCE_NAME"])
    logger.info("Agent Engine client initialized")


async def shutdown() -> None:
    pass

def call_agent(message: str, user_id: str = "system"):
    chunks = remote_app.stream_query(message=message, user_id=user_id)
    return get_llm_answer(chunks)
    
async def decide_alert(alert: dict, session_id: str = None) -> dict:
    if remote_app is None:
        raise RuntimeError("agentclient.startup() was not called")

    message = f"Triage this AML alert:\n\n{json.dumps(alert, indent=2, default=str)}"

    # 1. Stream response and extract pure text fragments directly
    text = await asyncio.get_running_loop().run_in_executor(None, call_agent, message, "system")
    text = text.strip()

    if not text:
        raise RuntimeError(f"Agent Engine returned no text for alert {alert.get('id')}")

    # 2. Clean markdown code blocks if they exist
    if text.startswith("```"):
        text = text.split("```", 1)[1].removeprefix("json")
        text = text.rsplit("```", 1)[0].strip()

    # 3. Parse directly into your Pydantic object
    decision = AgentDecision.model_validate_json(text)

    return {
        "alert_id": alert.get("id"),
        "outcome": decision.outcome,
        "confidence": decision.confidence,
        "reasoning": decision.reasoning,
        "mcp_queries": [],
        "session_id": session_id or f"session-{uuid.uuid4().hex[:8]}",
    }