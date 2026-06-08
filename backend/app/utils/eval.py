EvalLabel = str  # true_positive | true_negative | false_positive | false_negative | deferred


def compute_eval_outcome(agent_outcome: str, is_laundering: bool) -> EvalLabel:
    if agent_outcome == "route_to_analyst": # Defered
        return "deferred"
    positive = agent_outcome == "auto_escalate"
    if positive and is_laundering: # Correctly caught
        return "true_positive"
    if positive and not is_laundering: # Clean but escalated
        return "false_positive"
    if not positive and not is_laundering: # Correctly cleared
        return "true_negative"
    return "false_negative" # Missed laundering
