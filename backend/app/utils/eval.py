EvalLabel = str  # true_positive | true_negative | false_positive | false_negative | deferred


def compute_eval_outcome(agent_outcome: str, is_laundering: bool) -> EvalLabel:
    if agent_outcome == "route_to_analyst":
        return "deferred"
    positive = agent_outcome == "auto_escalate"
    if positive and is_laundering:
        return "true_positive"
    if positive and not is_laundering:
        return "false_positive"
    if not positive and not is_laundering:
        return "true_negative"
    return "false_negative"
