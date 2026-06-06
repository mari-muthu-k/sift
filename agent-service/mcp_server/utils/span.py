import json
import re 

def parse_output(text: str) -> dict:
    try:
        data = json.loads(text)
        return {"outcome": data.get("outcome"), "confidence": data.get("confidence")}
    except Exception:
        om = re.search(r'"outcome"\s*:\s*"([^"]+)"', text)
        cm = re.search(r'"confidence"\s*:\s*([\d.]+)', text)
        return {
            "outcome": om.group(1) if om else None,
            "confidence": float(cm.group(1)) if cm else None,
        }