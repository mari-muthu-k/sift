from datetime import datetime
from pydantic import BaseModel


class Alert(BaseModel):
    id: str
    customer_id: str
    amount: float
    counterparty: str
    counterparty_country: str
    typology: str
    raised_at: datetime
    customer_baseline_avg: float
    status: str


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


class Disposition(BaseModel):
    alert_id: str
    analyst_outcome: str
    noted_at: datetime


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
