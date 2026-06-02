import os 

def is_dev_mode() -> bool:
  return os.getenv("IS_DEV", "").lower() in ("1", "true", "yes")