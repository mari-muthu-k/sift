from collections import Counter
from datetime import datetime, timedelta, timezone
from ..log import logger
import httpx
from .api_client import (
    PHOENIX_PROJECT, BACKEND_URL,
    query_spans_by_name, query_spans_by_input_content,
)
from ..utils.alert import parse_alert_id, parse_amount, df_to_records
from ..utils.span import parse_output
from .const import CALL_LLM, LLM_SPAN_KIND

def recent_decisions_for_typology(typology: str, limit: int = 30) -> dict:
    logger.info("recent_decisions_for_typology [typology=%s limit=%d project=%s]", typology, limit, PHOENIX_PROJECT)

    try:
        spans = query_spans_by_name(CALL_LLM,exact=False)
        logger.info("Phoenix returned %d agent spans", len(spans))
    except Exception as exc:
        logger.error("Phoenix fetch failed: %s", exc)
        return {"typology": typology, "sample_size": 0, "note": f"Phoenix unavailable: {exc}"}

    matched = []
    for s in spans:
        input_text = str(s.get("attributes.input.value", ""))
        parsed = parse_output(str(s.get("attributes.llm.output_messages", "")))
        if not parsed["outcome"] or typology.lower() not in input_text.lower():
            continue

        quality = s.get("annotations.reasoning_quality")
        matched.append({
            "alert_id": parse_alert_id(input_text),
            "outcome": parsed["outcome"],
            "confidence": parsed["confidence"],
            "decided_at": str(s.get("start_time", "")),
            "reasoning_quality": quality,
        })

    logger.info("Typology filter: matched=%d / total=%d [typology=%s]", len(matched), len(spans), typology)
    
    if len(matched) == 0:
        return {"typology": typology, "sample_size": 0, "note": "no_matching_decisions"}
    
    matched.sort(key=lambda r: r["decided_at"], reverse=True)
    window = matched[:limit]

    outcome_counts = dict(Counter(r["outcome"] for r in window))
    quality_counts = dict(
        Counter(r["reasoning_quality"] if r["reasoning_quality"] else "unannotated" for r in window)
    )

    logger.info("Result: sample_size=%d outcome_counts=%s quality_counts=%s",
                 len(window), outcome_counts, quality_counts)

    return {
        "typology": typology,
        "sample_size": len(window),
        "outcome_counts": outcome_counts,
        "quality_counts": quality_counts,
        "recent_decisions": window[:5],
    }


def decisions_for_customer(customer_id: str, days: int = 30) -> dict:
    logger.info("decisions_for_customer [customer_id=%s days=%d]", customer_id, days)

    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    logger.info("Cutoff date: %s", cutoff)

    try:
        spans = query_spans_by_input_content(customer_id, span_kind=LLM_SPAN_KIND)
        logger.info("Phoenix returned %d agent spans", len(spans))
    except Exception as exc:
        logger.error("Phoenix fetch failed: %s", exc)
        return {"customer_id": customer_id, "decision_count": 0, "note": f"Phoenix unavailable: {exc}"}

    matched = []
    skipped_old = 0

    for s in spans:
        input_text = str(s.get("attributes.input.value", ""))
        # attributes.input.value is double-encoded JSON, so quotes appear as \"
        if f'\\"customer_id\\": \\"{customer_id}\\"' not in input_text:
            continue
        decided_at = str(s.get("start_time", ""))
        if decided_at and decided_at < cutoff:
            skipped_old += 1
            continue
        parsed = parse_output(str(s.get("attributes.llm.output_messages", "")))
        if not parsed["outcome"]:
            continue
        matched.append({
            "alert_id": parse_alert_id(input_text),
            "outcome": parsed["outcome"],
            "decided_at": decided_at,
            "amount": parse_amount(input_text),
        })

    logger.info("Customer filter: matched=%d skipped_old=%d [customer_id=%s]",
                 len(matched), skipped_old, customer_id)

    outcomes = [r["outcome"] for r in matched]
    if not outcomes:
        consistency = "no_prior_decisions"
    elif len(set(outcomes)) == 1:
        consistency = "consistent"
    else:
        consistency = "mixed"

    logger.info("Result: decision_count=%d consistency=%s [customer_id=%s]",
                 len(matched), consistency, customer_id)

    return {
        "customer_id": customer_id,
        "decision_count": len(matched),
        "outcomes": matched,
        "prior_routing_consistency": consistency,
    }


def recent_calibration_stats(typology: str) -> dict:
    logger.info("recent_calibration_stats [typology=%s]", typology)

    # dispositions live in FastAPI; Phoenix annotation flow can replace this later
    # TODO: replace with Phoenix annotation lookup once dispositions are logged as annotations
    url = f"{BACKEND_URL}/api/v1/dispositions"
    logger.info("Fetching dispositions from backend [url=%s typology=%s]", url, typology)

    try:
        resp = httpx.get(url, params={"typology": typology}, timeout=5.0)
        resp.raise_for_status()
        dispositions = resp.json()
        logger.info("Backend returned %d dispositions [typology=%s]", len(dispositions), typology)
    except Exception as exc:
        logger.warning("Backend unavailable: %s", exc)
        return {"typology": typology, "sample_size": 0, "calibration_gap": None, "note": "backend_unavailable"}

    if not dispositions:
        logger.info("No dispositions for typology=%s", typology)
        return {"typology": typology, "sample_size": 0, "calibration_gap": None, "note": "no_disposition_data"}

    correct = 0
    total_confidence = 0.0
    n = 0
    skipped_routed = 0
    for d in dispositions:
        agent_outcome = d.get("agent_outcome", "")
        analyst_outcome = d.get("analyst_outcome", "")
        confidence = d.get("agent_confidence")
        if not agent_outcome or not analyst_outcome or confidence is None:
            continue
        if agent_outcome == "route_to_analyst":
            skipped_routed += 1
            continue
        analyst_mapped = "auto_escalate" if analyst_outcome == "escalated" else "auto_clear"
        if agent_outcome == analyst_mapped:
            correct += 1
        total_confidence += confidence
        n += 1

    logger.info("Dispositions processed: total=%d comparable=%d correct=%d skipped_routed=%d",
                 len(dispositions), n, correct, skipped_routed)

    if n == 0:
        return {"typology": typology, "sample_size": 0, "calibration_gap": None, "note": "no_comparable_data"}

    actual_accuracy = correct / n
    claimed_avg = total_confidence / n
    gap = round(claimed_avg - actual_accuracy, 4)

    logger.info("Calibration: claimed=%.3f actual=%.3f gap=%+.3f [typology=%s n=%d]",
                 claimed_avg, actual_accuracy, gap, typology, n)

    return {
        "typology": typology,
        "sample_size": n,
        "claimed_avg_confidence": round(claimed_avg, 4),
        "actual_accuracy": round(actual_accuracy, 4),
        "calibration_gap": gap,
    }


def current_drift_signal(typology: str) -> dict:
    logger.info("current_drift_signal [typology=%s]", typology)

    try:
        spans = query_spans_by_input_content(typology, span_kind=LLM_SPAN_KIND)
        logger.info("Phoenix returned %d agent spans", len(spans))
    except Exception as exc:
        logger.error("Phoenix fetch failed: %s", exc)
        return {"typology": typology, "drift_detected": False, "note": f"Phoenix unavailable: {exc}"}

    url = f"{BACKEND_URL}/api/v1/dispositions"
    logger.info("Fetching dispositions for drift calc [url=%s typology=%s]", url, typology)
    try:
        resp = httpx.get(url, params={"typology": typology}, timeout=5.0)
        resp.raise_for_status()
        dispositions = {d["alert_id"]: d for d in resp.json()}
        logger.info("Backend returned %d dispositions", len(dispositions))
    except Exception as exc:
        logger.warning("Backend unavailable for drift calc: %s", exc)
        dispositions = {}

    matched = []
    for s in spans:
        input_text = str(s.get("attributes.input.value", ""))
        if typology.lower() not in input_text.lower():
            continue
        parsed = parse_output(str(s.get("attributes.llm.output_messages", "")))
        if not parsed["outcome"]:
            continue
        matched.append({
            "alert_id": parse_alert_id(input_text),
            "outcome": parsed["outcome"],
            "decided_at": str(s.get("start_time", "")),
        })

    matched.sort(key=lambda r: r["decided_at"], reverse=True)
    recent_window = matched[:200]
    prior_window = matched[200:400]

    logger.info("Window split: total=%d recent=%d prior=%d [typology=%s]",
                 len(matched), len(recent_window), len(prior_window), typology)

    def fp_rate(window: list) -> tuple[float, int]:
        fps, total = 0, 0
        for r in window:
            d = dispositions.get(r.get("alert_id"))
            if not d:
                continue
            agent_cleared = r["outcome"] == "auto_clear"
            analyst_escalated = d.get("analyst_outcome") == "escalated"
            agent_escalated = r["outcome"] == "auto_escalate"
            analyst_cleared = d.get("analyst_outcome") == "cleared"
            if (agent_cleared and analyst_escalated) or (agent_escalated and analyst_cleared):
                fps += 1
            total += 1
        return (fps / total if total > 0 else 0.0), total

    current_fp, current_n = fp_rate(recent_window)
    baseline_fp, baseline_n = fp_rate(prior_window)

    logger.info("FP rates: current=%.4f (n=%d) baseline=%.4f (n=%d) [typology=%s]",
                 current_fp, current_n, baseline_fp, baseline_n, typology)

    if current_n < 30 or baseline_n < 30:
        logger.info("Insufficient data: current_n=%d baseline_n=%d (need >=30)", current_n, baseline_n)
        return {
            "typology": typology,
            "drift_detected": False,
            "current_fp_rate": round(current_fp, 4),
            "baseline_fp_rate": round(baseline_fp, 4),
            "change_percent": 0.0,
            "note": "insufficient_data",
        }

    change = ((current_fp - baseline_fp) / baseline_fp * 100) if baseline_fp > 0 else 0.0
    drift_detected = abs(change) > 20

    logger.info("Drift result: detected=%s change=%.1f%% current_fp=%.4f baseline_fp=%.4f [typology=%s]",
                 drift_detected, change, current_fp, baseline_fp, typology)

    return {
        "typology": typology,
        "drift_detected": drift_detected,
        "current_fp_rate": round(current_fp, 4),
        "baseline_fp_rate": round(baseline_fp, 4),
        "change_percent": round(change, 2),
    }