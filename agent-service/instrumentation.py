import os
import logging
from phoenix.otel import register
from openinference.instrumentation.google_adk import GoogleADKInstrumentor

logger = logging.getLogger(__name__)


def setup_agent_tracing():
    # agent-service runs with --no-cpu-throttling so the batch span exporter
    # gets CPU time to flush after the response is sent; without it spans drop silently.
    project = os.getenv("PHOENIX_PROJECT_NAME", "aml-triage-agent")
    tp = register(project_name=project)
    GoogleADKInstrumentor().instrument(tracer_provider=tp)
    logger.info("Phoenix tracing initialized (project=%s)", project)
    return tp
