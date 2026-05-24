from datetime import datetime
from pydantic import BaseModel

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