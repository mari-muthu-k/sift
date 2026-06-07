from datetime import datetime
from pydantic import BaseModel


class FixProposal(BaseModel):
    id: str
    diagnosis: str
    change: str
    replay_accuracy_before: float
    replay_accuracy_after: float
    replay_regressions: int
    status: str
    proposed_at: datetime
