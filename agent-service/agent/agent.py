import asyncio
import os
import sys

from google.adk.agents.llm_agent import Agent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters
from opentelemetry import trace

from instrumentation import setup_agent_tracing
from log import logger
from models import AgentDecision
from prompts import ADAPTIVE_PROMPT_BLOCK, SYSTEM_PROMPT
from tools import get_tools

setup_agent_tracing()


def capture_span_ids(callback_context, llm_response):
    """Write parent and call_llm span IDs into session state.

    Called after each LLM turn while the call_llm span is still active
    (ADK uses end_on_exit=False when rebinding the span for this callback).
    The state delta flows back to the backend inside the /run response events.
    """
    current_span = trace.get_current_span()
    if not current_span or not current_span.is_recording():
        return None

    span_ctx = current_span.get_span_context()
    if not span_ctx.is_valid:
        return None

    callback_context.state["call_llm_span_id"] = format(span_ctx.span_id, "016x")

    parent = getattr(current_span, "parent", None)
    if parent and parent.is_valid:
        callback_context.state["parent_span_id"] = format(parent.span_id, "016x")

    return None

_AGENT_SERVICE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_server_params = StdioServerParameters(
    command=sys.executable,
    args=["-m", "mcp_server"],
    env={
        **os.environ,
        "PYTHONPATH": _AGENT_SERVICE_DIR,
    },
)

try:
    root_agent = Agent(
        model="gemini-2.5-flash",
        name="sift_aml_triage",
        instruction=SYSTEM_PROMPT + "\n\n" + ADAPTIVE_PROMPT_BLOCK,
        tools=[*get_tools(),
               McpToolset(
                 connection_params=StdioConnectionParams(
                     server_params=_server_params,
                     timeout=60,   # Phoenix get_spans_dataframe can be slow on first call
                 ))
        ],
        output_schema=AgentDecision,
        after_model_callback=capture_span_ids,
    )
    logger.info("root_agent initialized with %d total tools", len(get_tools()) + 1)
except Exception as e:
    logger.error(f"Failed to initialize root_agent: {e}")
    raise
