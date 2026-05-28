import os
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
