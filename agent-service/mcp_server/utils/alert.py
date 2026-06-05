import re

def parse_alert_id(text: str) -> str | None:
    m = re.search(r'"id"\s*:\s*"([^"]+)"', text)
    return m.group(1) if m else None

def parse_amount(text: str) -> float | None:
    m = re.search(r'"amount"\s*:\s*([\d.]+)', text)
    return float(m.group(1)) if m else None