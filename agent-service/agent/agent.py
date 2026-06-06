import asyncio
import os
import sys

from google.adk.agents.llm_agent import Agent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters

from instrumentation import setup_agent_tracing
from log import logger
from models import AgentDecision
from prompts import ADAPTIVE_PROMPT_BLOCK, SYSTEM_PROMPT
from tools import get_tools

setup_agent_tracing()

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
    )
    logger.info("root_agent initialized with %d total tools", len(get_tools()) + 1)
except Exception as e:
    logger.error(f"Failed to initialize root_agent: {e}")
    raise
