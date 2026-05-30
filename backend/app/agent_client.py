import json
import os
import httpx
from log import logger
from models.decision import AgentDecision

client: httpx.AsyncClient | None = None


class IdTokenAuth(httpx.Auth):
    def __init__(self, audience: str) -> None:
        import google.auth.transport.requests
        self._audience = audience
        self._transport = google.auth.transport.requests.Request()

    def auth_flow(self, request: httpx.Request):
        import google.oauth2.id_token
        token = google.oauth2.id_token.fetch_id_token(self._transport, self._audience)
        request.headers["Authorization"] = f"Bearer {token}"
        yield request


async def startup() -> None:
    global client
    url = os.environ["AGENT_SERVICE_URL"].rstrip("/")
    # K_SERVICE is injected by Cloud Run; its absence means local dev, no auth needed.
    auth = IdTokenAuth(audience=url) if os.getenv("K_SERVICE") else None
    client = httpx.AsyncClient(base_url=url, timeout=120.0, auth=auth)
    logger.info("agentclient connected to %s (auth=%s)", url, "id-token" if auth else "none")


async def shutdown() -> None:
    if client:
        await client.aclose()


def requireclient() -> httpx.AsyncClient:
    if client is None:
        raise RuntimeError("agentclient.startup() was not called")
    return client


async def decide_alert(alert: dict) -> dict:
    client = requireclient()

    session_resp = await client.post(
        "/apps/agent/users/system/sessions",
        json={},
    )
    session_resp.raise_for_status()
    session_id: str = session_resp.json()["id"]
    logger.info("agent session %s created for alert %s", session_id, alert.get("id"))

    alert_text = json.dumps(alert, indent=2, default=str)
    run_resp = await client.post(
        "/run",
        json={
            "app_name": "agent",
            "user_id": "system",
            "session_id": session_id,
            "new_message": {
                "role": "user",
                "parts": [{"text": f"Triage this AML alert:\n\n{alert_text}"}],
            },
        },
    )
    run_resp.raise_for_status()
    events: list[dict] = run_resp.json()

    agent_text: str | None = None
    for event in reversed(events):
        for part in (event.get("content") or {}).get("parts") or []:
            text = part.get("text", "").strip()
            if text:
                agent_text = text
                break
        if agent_text:
            break

    if agent_text is None:
        raise RuntimeError(f"agent-service returned no text for alert {alert.get('id')}")

    decision = AgentDecision.model_validate_json(agent_text)
    return {
        "alert_id": alert["id"],
        "outcome": decision.outcome,
        "confidence": decision.confidence,
        "reasoning": decision.reasoning,
        "mcp_queries": [],
        "session_id": session_id,
    }
