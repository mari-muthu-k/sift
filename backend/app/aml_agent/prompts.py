import os
from utils.file import read_file

PROMPT_FILE_PATH = os.getenv("PROMPT_FILE_PATH")
ADAPTIVE_PROMPT_FILE_PATH = os.getenv("ADAPTIVE_PROMPT_FILE_PATH")
if not PROMPT_FILE_PATH or not ADAPTIVE_PROMPT_FILE_PATH:
    raise ValueError("One or more prompt file paths are not set")

try : 
  SYSTEM_PROMPT = read_file(PROMPT_FILE_PATH).strip()
  ADAPTIVE_PROMPT_BLOCK = read_file(ADAPTIVE_PROMPT_FILE_PATH).strip()
  print("Successfully loaded prompt files")
except Exception as e:
    raise RuntimeError("Failed to read prompt files: " + str(e))