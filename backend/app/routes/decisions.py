import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from app import mock_data
from app.models import Decision, McpQuery

router = APIRouter()

_TYPOLOGY_ACCURACY = {
    "structuring": "Last 30 decisions on structuring alerts: 71% accuracy, claimed confidence 89%. Calibration gap of 18 points — model is overconfident on this typology.",
    "layering": "Last 30 decisions on layering alerts: 84% accuracy, claimed confidence 87%. Well-calibrated.",
    "shell_company": "Last 30 decisions on shell_company alerts: 76% accuracy, claimed confidence 79%. Slight underconfidence.",
    "smurfing": "Last 30 decisions on smurfing alerts: 68% accuracy, claimed confidence 74%. Model struggles with sub-threshold clustering.",
}


def _build_reasoning(alert, outcome):
    ratio = alert.amount / alert.customer_baseline_avg
    if ratio < 0.8:
        vs = f"{(1 - ratio) * 100:.0f}% below customer baseline"
    elif ratio < 1.3:
        vs = f"within normal range ({ratio:.1f}x baseline)"
    else:
        vs = f"{ratio:.1f}x above customer baseline"

    steps = [
        f"Counterparty '{alert.counterparty}' ({alert.counterparty_country}) checked against OFAC and FinCEN watchlists — no direct hits.",
        f"Transaction of ${alert.amount:,.0f} is {vs} (customer average ${alert.customer_baseline_avg:,.0f}).",
    ]

    t, a = alert.typology, alert.amount
    if t == "structuring" and a < 10_000:
        steps.append("Amount falls in the $9,000–$9,999 cluster flagged as high false-positive by recent calibration data.")
        steps.append("No prior structuring pattern or network activity detected for this customer in the last 90 days.")
    elif t == "structuring":
        steps.append("Amount exceeds common reporting thresholds, reducing likelihood of deliberate avoidance.")
    elif t == "layering":
        steps.append(f"Payment route includes a {alert.counterparty_country} correspondent — elevated-risk corridor for layering.")
        if a >= 50_000:
            steps.append("Transaction size exceeds the 75th percentile for layering-typology alerts this quarter.")
    elif t == "shell_company":
        steps.append(f"'{alert.counterparty}' shows limited verifiable operating history in public business registries.")
        if a >= 100_000:
            steps.append("Payment size is disproportionate to any known legitimate purpose for an entity of this profile.")
    elif t == "smurfing":
        steps.append("Network analysis checked for linked sub-threshold deposits across associated accounts in the prior 72 hours.")

    final = {
        "auto_clear": "Aggregate risk score below escalation threshold — cleared without analyst review.",
        "auto_escalate": "Risk score exceeds auto-escalate threshold — referred to SAR team without analyst review.",
        "route_to_analyst": "Risk score in indeterminate range — routed to analyst for manual review.",
    }
    steps.append(final[outcome])
    return steps


def _build_mcp_queries(alert, outcome):
    t, a = alert.typology, alert.amount
    queries = [
        McpQuery(
            query_type="customer_history",
            query=f"Retrieve transaction history and AML flag status for customer {alert.customer_id} over the last 12 months",
            result=f"Customer {alert.customer_id} has 40+ prior transactions averaging ${alert.customer_baseline_avg:,.0f}. No prior AML flags on record.",
            influenced_decision=False,
        ),
        McpQuery(
            query_type="recent_accuracy",
            query=f"What is the model's recent decision accuracy on {t} alerts?",
            result=_TYPOLOGY_ACCURACY[t],
            influenced_decision=t == "structuring",
        ),
    ]
    if a >= 50_000:
        queries.append(McpQuery(
            query_type="calibration",
            query=f"Is confidence well-calibrated for {t} alerts above $50,000?",
            result=f"Calibration on {t} alerts above $50K: claimed confidence 84%, empirical accuracy 79%. Slight overconfidence detected.",
            influenced_decision=False,
        ))
    if t == "structuring":
        queries.append(McpQuery(
            query_type="drift",
            query="Are there active drift signals for the structuring typology?",
            result=(
                "Active drift signal: structuring false_positive_rate has risen from 0.18 to 0.31 over the last 30 days. "
                "A fix proposal is pending review."
            ) if a < 10_000 else "No active drift signals for structuring alerts above $10,000.",
            influenced_decision=a < 10_000,
        ))
    return queries


def _make_decision(alert) -> Decision:
    # Rule: structuring under $10K → auto_clear (this band is the active drift-signal target);
    #       amount ≥ $200K → auto_escalate; shell_company or smurfing → route_to_analyst;
    #       layering ≥ $50K → route_to_analyst; everything else → auto_clear.
    # TODO: replace with real Gemini agent
    t, a = alert.typology, alert.amount
    if t == "structuring" and a < 10_000:
        outcome, confidence = "auto_clear", 0.78
    elif a >= 200_000:
        outcome, confidence = "auto_escalate", 0.91
    elif t in ("shell_company", "smurfing"):
        outcome, confidence = "route_to_analyst", 0.67
    elif a >= 50_000:
        outcome, confidence = "route_to_analyst", 0.74
    else:
        outcome, confidence = "auto_clear", 0.83

    return Decision(
        alert_id=alert.id,
        outcome=outcome,
        confidence=confidence,
        reasoning=_build_reasoning(alert, outcome),
        mcp_queries=_build_mcp_queries(alert, outcome),
        decided_at=datetime.now(timezone.utc),
    )


@router.get("/decisions/{alert_id}")
def get_decision(alert_id: str) -> Decision:
    d = mock_data.decisions_by_alert.get(alert_id)
    if d is None:
        raise HTTPException(status_code=404, detail="No decision found for this alert")
    return d


@router.post("/decisions/{alert_id}")
async def decide_alert(alert_id: str) -> Decision:
    alert = mock_data.alerts_by_id.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    existing = mock_data.decisions_by_alert.get(alert_id)
    if existing:
        return existing

    await asyncio.sleep(0.4)  # slight delay so the UI can show the agent "thinking"

    decision = _make_decision(alert)
    mock_data.decisions_by_alert[alert_id] = decision

    updated = alert.model_copy(update={"status": "decided"})
    mock_data.alerts_by_id[alert_id] = updated
    for i, a in enumerate(mock_data.alerts):
        if a.id == alert_id:
            mock_data.alerts[i] = updated
            break

    return decision
