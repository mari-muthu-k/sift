from datetime import datetime
from pydantic import BaseModel


class DispositionRequest(BaseModel):
    outcome: str
    rationale: str | None = None


class Disposition(BaseModel):
    alert_id: str
    analyst_outcome: str
    noted_at: datetime
    rationale: str | None = None
