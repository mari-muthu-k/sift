import re
from pandas import DataFrame

def parse_alert_id(text: str) -> str | None:
    # handles both "id": "A030" and \"id\": \"A030\" (double-encoded JSON)
    m = re.search(r'\\?"id\\?"\s*:\s*\\?"([^"\\]+)', text)
    return m.group(1) if m else None

def parse_amount(text: str) -> float | None:
    # handles both "amount": 6400 and \"amount\": 6400
    m = re.search(r'\\?"amount\\?"\s*:\s*([\d.]+)', text)
    return float(m.group(1)) if m else None

def df_to_records(df: DataFrame) -> list[dict]:
    if df is None or df.empty:
        return []
    return df.to_dict(orient="records")