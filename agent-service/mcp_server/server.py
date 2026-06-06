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

    Returns the count of past decisions by outcome (auto_clear / auto_escalate /
    route_to_analyst), the distribution of reasoning-quality annotations left by
    analysts, and the 5 most recent individual decisions.

    Use this before deciding on a new alert to understand whether the agent has
    been reliable on similar cases. If past decisions on this typology were mostly
    routed to analysts, or if reasoning quality was rated weak or insufficient, be
    more conservative and lower your confidence accordingly.
    """
    logger.info("Tool called: check_recent_accuracy [typology=%s]", typology)
    result = recent_decisions_for_typology(typology)
    logger.info("Tool done: check_recent_accuracy -> sample_size=%d", result.get("sample_size", 0))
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

    Returns the average confidence the agent claimed, the actual accuracy measured
    against analyst dispositions, and the calibration gap (claimed minus actual).
    A positive gap means the agent was overconfident; negative means underconfident.

    Use this before assigning a high confidence score to verify that confidence has
    been reliable lately on this typology. If the calibration gap is large (above
    0.10), scale your confidence down by roughly the size of the gap. If sample
    size is zero, no disposition data is available yet and you can proceed normally.
    """
    logger.info("Tool called: check_calibration [typology=%s]", typology)
    result = recent_calibration_stats(typology)
    logger.info("Tool done: check_calibration -> sample_size=%d gap=%s",
                 result.get("sample_size", 0), result.get("calibration_gap"))
    return result


@mcp.tool()
def check_drift(typology: str) -> dict:
    """Check whether the agent's performance on this typology has drifted recently.

    Compares the false-positive rate (agent and analyst disagreements) between the
    most recent 200 decisions and the 200 decisions before that. Returns
    drift_detected=true if the FP rate changed by more than 20% relative to the
    baseline. Returns note='insufficient_data' if fewer than 30 dispositioned
    decisions exist in either window.

    Use this when about to auto-decide on a typology that may be experiencing
    drift. If drift is detected, prefer routing to an analyst over auto-clearing or
    auto-escalating, regardless of your computed confidence.
    """
    logger.info("Tool called: check_drift [typology=%s]", typology)
    result = current_drift_signal(typology)
    logger.info("Tool done: check_drift -> drift_detected=%s note=%s",
                 result.get("drift_detected"), result.get("note", ""))
    return result