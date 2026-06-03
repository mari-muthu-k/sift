# IMPORT THIS:
from vertexai.agent_engines import AdkApp
from agent.agent import root_agent
from log import logger

try:
    wrapped_agent = AdkApp(agent=root_agent)
    logger.info("root_agent initialized and wrapped in AdkApp")
except Exception as e:
    logger.error(f"Failed to initialize root_agent: {e}")
    raise