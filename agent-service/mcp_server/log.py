import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [mcp_server] %(levelname)s %(name)s — %(message)s",
)

logger = logging.getLogger("sift.mcp_server.server")