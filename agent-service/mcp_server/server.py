from mcp.server.fastmcp import FastMCP
from .phoenix.queries import (
    current_drift_signal,
    decisions_for_customer,
    recent_calibration_stats,
    recent_decisions_for_typology,
)
from log import logger

mcp = FastMCP("sift-phoenix")

@mcp.tool()
def check_recent_accuracy(typology: str) -> dict:
    """Look up how the agent has performed recently on this typology.

    Returns accuracy (tp+tn / all evaluated), fn_rate, deferral_rate, a breakdown of
    eval_outcome counts (true_positive, true_negative, false_positive, false_negative,
    deferred), reasoning-quality annotation counts, recent decisions, and recent_feedback
    containing human analyst overrides and reasoning quality.

    A high fn_rate means the agent has been missing genuine laundering cases on this
    typology. If fn_rate > 0.15, lower your confidence and prefer escalate or
    route_to_analyst over auto_clear.

    If recent_feedback is provided, pay close attention to 'analyst_rationale' and 'reasoning_quality'.
    If past decisions had weak reasoning or human overrides, incorporate the analyst's rationale into
    your current decision logic to avoid repeating the same mistakes.
    """
    logger.info("Tool called: check_recent_accuracy [typology=%s]", typology)
    result = recent_decisions_for_typology(typology)
    logger.info("Tool done: check_recent_accuracy -> sample_size=%d accuracy=%s fn_rate=%s",
                result.get("sample_size", 0), result.get("accuracy"), result.get("fn_rate"))
    return result


@mcp.tool()
def check_customer_history(customer_id: str) -> dict:
    """Look up the agent's prior decisions on alerts for this customer.

    Returns the list of prior alert decisions (outcome, amount, date) and a
    consistency flag: 'consistent' if all prior decisions had the same outcome,
    'mixed' if outcomes varied, or 'no_prior_decisions' if this is the first alert
    for the customer.

    Use this when a customer has appeared in prior alerts to avoid flip-flopping
    between outcomes. If prior routing was consistent, maintain that direction
    unless something has materially changed in the current alert.
    """
    logger.info("Tool called: check_customer_history [customer_id=%s]", customer_id)
    result = decisions_for_customer(customer_id)
    logger.info("Tool done: check_customer_history -> decision_count=%d consistency=%s",
                result.get("decision_count", 0), result.get("prior_routing_consistency"))
    return result


@mcp.tool()
def check_calibration(typology: str) -> dict:
    """Check how well the agent's confidence matched actual outcomes on this typology.

    Returns claimed_avg_confidence, actual_accuracy (from eval_outcome ground truth),
    calibration_gap (claimed minus actual), and a per_band breakdown by confidence
    bucket (0–50%, 50–70%, 70–85%, 85–100%).

    A positive gap means the agent was overconfident in that band. If the gap in your
    current confidence band exceeds 0.10, scale your confidence down by roughly the
    size of the gap. If sample_size is 0 or note is 'no_eval_data', no ground-truth
    annotations exist yet — proceed normally.
    """
    logger.info("Tool called: check_calibration [typology=%s]", typology)
    result = recent_calibration_stats(typology)
    logger.info("Tool done: check_calibration -> sample_size=%d gap=%s",
                result.get("sample_size", 0), result.get("calibration_gap"))
    return result


@mcp.tool()
def check_drift(typology: str) -> dict:
    """Check whether the agent's error rates on this typology have drifted recently.

    Compares fp_rate and fn_rate between the most recent 200 evaluated decisions and
    the 200 before that. Returns drift_detected=true if either rate changed by more
    than 20% relative to baseline. Also returns fp_change_pct and fn_change_pct.
    Returns note='insufficient_data' if fewer than 30 evaluated decisions exist in
    either window.

    A rising fn_change_pct means the agent is increasingly missing laundering —
    prefer escalate or route_to_analyst over auto_clear if drift is detected.
    A rising fp_change_pct means the agent is increasingly raising false alarms —
    prefer auto_clear or route_to_analyst over escalation if drift is detected.
    """
    logger.info("Tool called: check_drift [typology=%s]", typology)
    result = current_drift_signal(typology)
    logger.info("Tool done: check_drift -> drift_detected=%s note=%s",
                result.get("drift_detected"), result.get("note", ""))
    return result