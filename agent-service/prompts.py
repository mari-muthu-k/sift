import os
from utils.file import read_file
from log import logger

_dir = os.path.dirname(__file__)
PROMPT_FILE_PATH = os.getenv("PROMPT_FILE_PATH", os.path.join(_dir, "prompts", "aml_prompt_v1.txt"))
ADAPTIVE_PROMPT_FILE_PATH = os.getenv("ADAPTIVE_PROMPT_FILE_PATH", os.path.join(_dir, "prompts", "adaptive_prompt.txt"))

try:
    SYSTEM_PROMPT = read_file(PROMPT_FILE_PATH).strip()
    ADAPTIVE_PROMPT_BLOCK = read_file(ADAPTIVE_PROMPT_FILE_PATH).strip()
    logger.info("Loaded prompt files")
except Exception as e:
    raise RuntimeError(f"Failed to read prompt files: {e}")
