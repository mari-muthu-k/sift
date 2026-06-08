def expected_outcome(laundering_rate: float) -> str:
    # TODO: tune this threshold against recall/precision trade-off for production risk appetite
    return "auto_escalate" if laundering_rate >= 0.5 else "auto_clear"


def eval_outcome(decision_outcome: str, expected: str) -> str:
    predicted_positive = decision_outcome in ("auto_escalate", "route_to_analyst")
    ground_truth_positive = expected == "auto_escalate"

    if predicted_positive and ground_truth_positive: # auto_escalate and auto_escalate
        return "true_positive" # Correctly caught
    if predicted_positive and not ground_truth_positive: # auto_escalate and auto_clear
        return "false_positive" # Clean, escalated
    if not predicted_positive and ground_truth_positive: # auto_clear and auto_escalate
        return "false_negative" # Missed laundering
    return "true_negative" # Correctly cleared
