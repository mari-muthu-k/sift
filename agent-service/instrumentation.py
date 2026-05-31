import os
import logging

logger = logging.getLogger(__name__)


def fetch_secret(project: str, secret_id: str) -> str | None:
    try:
        from google.cloud import secretmanager
        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project}/secrets/{secret_id}/versions/latest"
        resp = client.access_secret_version(request={"name": name})
        return resp.payload.data.decode("utf-8").strip()
    except Exception as exc:
        logger.warning("Could not fetch secret %s: %s", secret_id, exc)
        return None


def setup_agent_tracing():
    try:
        from phoenix.otel import register
        from openinference.instrumentation.google_adk import GoogleADKInstrumentor

        project = os.getenv("GOOGLE_CLOUD_PROJECT")

        api_key = os.getenv("PHOENIX_API_KEY") or fetch_secret(project, "phoenix-api-key")
        endpoint = os.getenv("PHOENIX_COLLECTOR_ENDPOINT") or fetch_secret(project, "phoenix-collector-endpoint")

        if api_key:
            os.environ["PHOENIX_API_KEY"] = api_key
        if endpoint:
            os.environ["PHOENIX_COLLECTOR_ENDPOINT"] = endpoint

        phoenix_project = os.getenv("PHOENIX_PROJECT_NAME", "Sift")
        tp = register(project_name=phoenix_project)
        GoogleADKInstrumentor().instrument(tracer_provider=tp)
        logger.info("Phoenix tracing initialized (project=%s)", phoenix_project)
        return tp
    except Exception as exc:
        logger.warning("Phoenix tracing unavailable, continuing without it: %s", exc)
        return None
