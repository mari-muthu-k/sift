from datetime import datetime
from pydantic import BaseModel

class DriftSignal(BaseModel):
    typology: str
    metric: str
    baseline: float
    current: float
    detected_at: datetime

class FixProposal(BaseModel):
    id: str
    diagnosis: str
    change: str
    replay_accuracy_before: float
    replay_accuracy_after: float
    replay_regressions: int
    status: str
    proposed_at: datetime
