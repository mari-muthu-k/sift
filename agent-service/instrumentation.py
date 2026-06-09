import os
from log import logger
from contextlib import contextmanager
from opentelemetry import context as otel_context, trace
from opentelemetry.trace import INVALID_SPAN_CONTEXT, NonRecordingSpan, StatusCode, Tracer
from phoenix.otel import register
from utils.mode import is_dev_mode
from openinference.instrumentation import TraceConfig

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
        project = os.getenv("GOOGLE_CLOUD_PROJECT")

        api_key = os.getenv("PHOENIX_API_KEY") or fetch_secret(project, "phoenix-api-key")
        endpoint = os.getenv("PHOENIX_COLLECTOR_ENDPOINT") or fetch_secret(project, "phoenix-collector-endpoint")
        if api_key:
           os.environ.setdefault("PHOENIX_API_KEY", api_key)
        if endpoint:
           os.environ.setdefault("PHOENIX_COLLECTOR_ENDPOINT", endpoint)

        phoenix_project = os.getenv("PHOENIX_PROJECT_NAME", "Sift")

        if is_dev_mode():
          logger.info("Initializing Phoenix tracing (project=%s) in Dev mode", phoenix_project)
          tp = register(
            project_name=phoenix_project,
            auto_instrument=True,
            set_global_tracer_provider=True
          )
          logger.info("Phoenix tracing initialized (project=%s) in Dev mode", phoenix_project)
        else:
            from openinference.instrumentation.google_adk import GoogleADKInstrumentor
            logger.info("Initializing Phoenix tracing (project=%s) in Prod mode", phoenix_project)
            tp = register(
                project_name=phoenix_project,
                batch=False,
                set_global_tracer_provider=False,
            )
            GoogleADKInstrumentor().instrument(
                tracer_provider=tp,
                config=TraceConfig(hide_inputs=False, hide_outputs=False),
            )
            logger.info("Phoenix tracing initialized (project=%s) in Prod mode", phoenix_project)
        return tp
    except Exception as exc:
        import traceback
        logger.error("Phoenix tracing unavailable: %s\n%s", exc, traceback.format_exc())
        return None


def event(name: str, **attributes):
    trace.get_current_span().add_event(name, attributes=attributes)


@contextmanager
def span(tracer: Tracer, name: str, **attributes):
    with tracer.start_as_current_span(name) as s:
        for k, v in attributes.items():
            s.set_attribute(k, v)
        try:
            yield s
        except Exception as exc:
            s.set_status(StatusCode.ERROR, str(exc))
            s.record_exception(exc)
            raise

@contextmanager
def new_trace(tracer: Tracer, name: str, **attributes):
    token = otel_context.attach(
        trace.set_span_in_context(NonRecordingSpan(INVALID_SPAN_CONTEXT))
    )
    try:
        with tracer.start_as_current_span(name) as s:
            for k, v in attributes.items():
                s.set_attribute(k, v)
            try:
                yield s
            except Exception as exc:
                s.set_status(StatusCode.ERROR, str(exc))
                s.record_exception(exc)
                raise
    finally:
        otel_context.detach(token)