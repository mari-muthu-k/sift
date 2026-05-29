import os
from contextlib import contextmanager
from opentelemetry import context as otel_context, trace
from opentelemetry.trace import INVALID_SPAN_CONTEXT, NonRecordingSpan, StatusCode
from phoenix.otel import register

# deployed=True uses an isolated provider; Agent Engine shuts down the global one during init


def setup_tracing(deployed: bool = False):
    project_name = os.getenv("PHOENIX_PROJECT_NAME", "Sift")
    tracer_provider = register(
        project_name=project_name,
        auto_instrument=True,
        set_global_tracer_provider=not deployed,
    )

    return tracer_provider


def event(name: str, **attributes):
    trace.get_current_span().add_event(name, attributes=attributes)


@contextmanager
def span(name: str, **attributes):
    tracer = trace.get_tracer(__name__)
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
def new_trace(name: str, **attributes):
    tracer = trace.get_tracer(__name__)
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
