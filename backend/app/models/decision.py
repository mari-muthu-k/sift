from datetime import datetime
from pydantic import BaseModel
from typing import Literal

class McpQuery(BaseModel):
    query_type: str
    query: str
    result: str
    influenced_decision: bool

class Decision(BaseModel):
    alert_id: str
    outcome: str
    confidence: float
    reasoning: list[str]
    mcp_queries: list[McpQuery]
    decided_at: datetime
    decision_id: str | None = None
    parent_span_id: str | None = None
    call_llm_span_id: str | None = None

class AgentDecision(BaseModel):
    outcome: Literal["auto_clear", "auto_escalate", "route_to_analyst"]
    confidence: float
    reasoning: list[str]