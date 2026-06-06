import logging
import os
if os.getenv("IS_DEV") == "true":
    _LOG_FILE = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "mcp_server.log",
        )
    fmt = logging.Formatter("%(asctime)s [mcp_server] %(levelname)s %(name)s — %(message)s")
    file_handler = logging.FileHandler(_LOG_FILE, mode="a", encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(fmt)
    logging.getLogger().addHandler(file_handler)

logger = logging.getLogger("sift.mcp_server")
logger.setLevel(logging.INFO)
