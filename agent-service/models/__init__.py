from typing import Literal
from pydantic import BaseModel


class AgentDecision(BaseModel):
    outcome: Literal["auto_clear", "auto_escalate", "route_to_analyst"]
    confidence: float
    reasoning: list[str]
