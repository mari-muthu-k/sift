from typing import Any, Literal
from pydantic import BaseModel


class AlertInput(BaseModel):
    id: str
    amount: float
    counterparty: str
    counterparty_country: str
    typology: Literal["structuring", "layering", "shell_company", "smurfing"]
    customer_baseline_avg: float


class DecisionInput(BaseModel):
    outcome: Literal["auto_clear", "auto_escalate","route_to_analyst"]
    confidence: float
    reasoning: list[str]
    mcp_queries: list[Any] = []


class JudgeRequest(BaseModel):
    alert: AlertInput
    decision: DecisionInput


class JudgeResponse(BaseModel):
    eval_outcome: Literal["true_positive", "true_negative", "false_positive", "false_negative"]
    reasoning_quality: Literal["strong", "weak", "insufficient_evidence"]
    expected_outcome: Literal["auto_escalate", "auto_clear","route_to_analyst"]
    ground_truth_basis: str
    rationale: str


# output_schema for the formatter sub-agent (no eval_outcome — computed in Python)
class FormatterOutput(BaseModel):
    reasoning_quality: Literal["strong", "weak", "insufficient_evidence"]
    rationale: str

class BundleItem(BaseModel):
    alert_id: str
    analyst_outcome: str
    analyst_rationale: str
    agent_outcome: str | None = None
    agent_confidence: float | None = None
    agent_reasoning: list[str] = []
    span_input: str = ""


class ConsolidateRequest(BaseModel):
    typology: str
    bundle: list[BundleItem]
    approved_entries: list[str] = []


class ConsolidateResponse(BaseModel):
    lesson: str | None = None
    supporting_alert_ids: list[str] = []
    confidence: str = "low"


# output_schema for the consolidation agent
class ConsolidationOutput(BaseModel):
    lesson: str | None = None
    supporting_alert_ids: list[str] = []
    confidence: Literal["high", "medium", "low"] = "low"
