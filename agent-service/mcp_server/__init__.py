
import os
import argparse

from log import logger

parser = argparse.ArgumentParser()
parser.add_argument("--dev_mode", default=False)
parser.add_argument("--phoenix_api_key",default=None)
args = parser.parse_args()

if args.phoenix_api_key:
    logger.info("Received API key in the args")
    os.environ["PHOENIX_API_KEY"] = args.phoenix_api_key

from .server import mcp

if args.dev_mode:
    logger.info("Running in development mode with debug logging enabled")
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=9000,
    )
else:
    mcp.run()