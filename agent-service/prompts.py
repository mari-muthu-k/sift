import os
from utils.file import read_file
from log import logger

PROMPT_FILE_PATH = os.getenv("PROMPT_FILE_PATH")
ADAPTIVE_PROMPT_FILE_PATH = os.getenv("ADAPTIVE_PROMPT_FILE_PATH")

if not PROMPT_FILE_PATH or not ADAPTIVE_PROMPT_FILE_PATH:
    raise ValueError("PROMPT_FILE_PATH and ADAPTIVE_PROMPT_FILE_PATH must be set")

try:
    SYSTEM_PROMPT = read_file(PROMPT_FILE_PATH).strip()
    ADAPTIVE_PROMPT_BLOCK = read_file(ADAPTIVE_PROMPT_FILE_PATH).strip()
    logger.info("Loaded prompt files")
except Exception as e:
    raise RuntimeError(f"Failed to read prompt files: {e}")
