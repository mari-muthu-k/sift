from datetime import datetime
from pydantic import BaseModel


class DriftSignal(BaseModel):
    typology: str
    metric: str
    baseline: float
    current: float
    detected_at: datetime
