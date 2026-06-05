import json

MCP_TOOLS = {
    "check_recent_accuracy": "recent_accuracy",
    "check_customer_history": "customer_history",
    "check_calibration": "calibration",
    "check_drift": "drift",
}


def _format_query(tool_name: str, args: dict) -> str:
    if tool_name == "check_recent_accuracy":
        return f"Recent accuracy check on {args.get('typology', '?')} alerts"
    if tool_name == "check_customer_history":
        return f"Prior decisions on customer {args.get('customer_id', '?')}"
    if tool_name == "check_calibration":
        return f"Calibration check on {args.get('typology', '?')} alerts"
    if tool_name == "check_drift":
        return f"Drift signal check on {args.get('typology', '?')}"
    return str(args)


def _format_result(tool_name: str, raw: dict | None) -> str:
    if not raw:
        return "No result"
    # ADK wraps MCP responses as {"result": ...}; unwrap if present
    result = raw.get("result", raw) if isinstance(raw, dict) else raw
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except Exception:
            return result

    if tool_name == "check_recent_accuracy":
        n = result.get("sample_size", 0)
        if n == 0:
            return result.get("note", "No past cases found")
        counts = result.get("outcome_counts", {})
        typology = result.get("typology", "?")
        parts = ", ".join(f"{k}: {v}" for k, v in counts.items())
        return f"{n} recent {typology} decisions — {parts}"

    if tool_name == "check_customer_history":
        n = result.get("decision_count", 0)
        cid = result.get("customer_id", "?")
        consistency = result.get("prior_routing_consistency", "unknown")
        return f"{n} prior decision(s) on {cid}: routing is {consistency}"

    if tool_name == "check_calibration":
        n = result.get("sample_size", 0)
        if n == 0:
            return result.get("note", "No calibration data")
        claimed = result.get("claimed_avg_confidence", 0)
        actual = result.get("actual_accuracy", 0)
        gap = result.get("calibration_gap", 0)
        sign = "+" if gap >= 0 else ""
        return (
            f"{n} dispositions: claimed {claimed:.0%} confidence, "
            f"actual {actual:.0%} accuracy, gap {sign}{gap:.0%}"
        )

    if tool_name == "check_drift":
        note = result.get("note", "")
        if note == "insufficient_data":
            return "Insufficient data for drift detection"
        drift = result.get("drift_detected", False)
        change = result.get("change_percent", 0.0)
        sign = "+" if change >= 0 else ""
        return f"Drift {'detected' if drift else 'not detected'}: FP rate change {sign}{change:.1f}%"

    return str(result)


def _influenced(query_type: str, args: dict, reasoning: str) -> bool:
    # heuristic for now; could ask the LLM to mark this directly later
    r = reasoning.lower()
    if query_type == "recent_accuracy":
        return args.get("typology", "").lower() in r and ("accuracy" in r or "track record" in r)
    if query_type == "customer_history":
        return args.get("customer_id", "").lower() in r
    if query_type == "calibration":
        return "calibrat" in r
    if query_type == "drift":
        return "drift" in r
    return False


def extract_mcp_queries(events: list, reasoning: str) -> list[dict]:
    """Walk ADK events and build McpQuery dicts for every MCP tool call made."""
    calls: dict[str, dict] = {}  # tool_name -> {args, response}

    for event in events:
        for part in (event.get("content") or {}).get("parts") or []:
            fc = part.get("function_call")
            if fc and fc.get("name") in MCP_TOOLS:
                name = fc["name"]
                calls.setdefault(name, {"args": {}, "response": None})
                calls[name]["args"] = fc.get("args") or {}

            fr = part.get("function_response")
            if fr and fr.get("name") in MCP_TOOLS:
                name = fr["name"]
                calls.setdefault(name, {"args": {}, "response": None})
                calls[name]["response"] = fr.get("response")

    result = []
    for tool_name, data in calls.items():
        result.append({
            "query_type": MCP_TOOLS[tool_name],
            "query": _format_query(tool_name, data["args"]),
            "result": _format_result(tool_name, data["response"]),
            "influenced_decision": _influenced(MCP_TOOLS[tool_name], data["args"], reasoning),
        })
    return result