from datetime import datetime
from pydantic import BaseModel


class DispositionRequest(BaseModel):
    outcome: str

class Disposition(BaseModel):
    alert_id: str
    analyst_outcome: str
    noted_at: datetime