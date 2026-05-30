import logging
from instrumentation import setup_agent_tracing
from google.adk.agents.llm_agent import Agent
from .tools import get_tools
from .prompts import SYSTEM_PROMPT, ADAPTIVE_PROMPT_BLOCK
from .models import AgentDecision

logger = logging.getLogger(__name__)

setup_agent_tracing()

try:
    root_agent = Agent(
        model="gemini-2.5-flash",
        name="sift_aml_triage",
        instruction=SYSTEM_PROMPT + "\n\n" + ADAPTIVE_PROMPT_BLOCK,
        tools=get_tools(),
        output_schema=AgentDecision,
    )
    logger.info("root_agent initialized")
except Exception as e:
    logger.error(f"Failed to initialize root_agent: {e}")
    raise
