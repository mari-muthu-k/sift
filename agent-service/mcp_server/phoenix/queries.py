from collections import Counter
from datetime import datetime, timedelta, timezone
from ..log import logger
from .api_client import get_decision_spans, query_spans_by_input_content, query_spans_by_custom_query, get_decision_spans_by_typology
from ..utils.alert import parse_alert_id, parse_amount
from ..utils.span import parse_output
from .const import LLM_SPAN_KIND

CONFIDENCE_BANDS = [(0.0, 0.5), (0.5, 0.7), (0.7, 0.85), (0.85, 1.01)]


def _confidence_band(confidence: float) -> str:
    for lo, hi in CONFIDENCE_BANDS:
        if lo <= confidence < hi:
            return f"{lo:.0%}–{hi:.0%}"
    return "other"


def _matches_typology(span: dict, typology: str) -> bool:
    input_text = str(span.get("attributes.input.value", ""))
    return typology.lower() in input_text.lower()


def _parse_outcome_and_confidence(span: dict) -> dict | None:
    output_text = str(span.get("attributes.llm.output_messages", ""))
    parsed = parse_output(output_text)
    return parsed if parsed["outcome"] else None


def recent_decisions_for_typology(typology: str, limit: int = 30) -> dict:
    logger.info("recent_decisions_for_typology [typology=%s limit=%d]", typology, limit)
    try:
        decision_spans = query_spans_by_custom_query(
            "span_kind == 'llm' and '"+typology+"' in input.value and 'confidence' in output.value and 'outcome' in output.value"
        )
        logger.info("fetched %d decision spans", len(decision_spans))
    except Exception as exc:
        logger.error("Phoenix unavailable: %s", exc)
        return {"typology": typology, "sample_size": 0, "note": f"Phoenix unavailable: {exc}"}

    eval_tally = {
        "true_positive": 0, "true_negative": 0,
        "false_positive": 0, "false_negative": 0, "deferred": 0,
    }
    reasoning_quality_counts: Counter = Counter()
    matched_decisions = []
    recent_feedback = []

    for span in decision_spans:
        if not _matches_typology(span, typology):
            continue
        decision = _parse_outcome_and_confidence(span)
        if not decision:
            continue

        eval_outcome = span.get("annotations.eval_outcome") or "deferred"
        eval_tally[eval_outcome] = eval_tally.get(eval_outcome, 0) + 1

        reasoning_quality = span.get("annotations.reasoning_quality")
        if reasoning_quality:
            reasoning_quality_counts[reasoning_quality] += 1

        disposition_rationale = span.get("annotations.disposition_rationale")
        decided_at = str(span.get("start_time", ""))

        matched_decisions.append({
            "alert_id": parse_alert_id(str(span.get("attributes.input.value", ""))),
            "outcome": decision["outcome"],
            "eval_outcome": eval_outcome,
            "decided_at": decided_at,
        })

        if disposition_rationale or reasoning_quality in ("weak", "insufficient_evidence"):
            recent_feedback.append({
                "alert_id": parse_alert_id(str(span.get("attributes.input.value", ""))),
                "outcome": decision["outcome"],
                "eval_outcome": eval_outcome,
                "reasoning_quality": reasoning_quality,
                "analyst_rationale": disposition_rationale,
                "decided_at": decided_at,
            })

    matched_decisions.sort(key=lambda d: d["decided_at"], reverse=True)
    recent_feedback.sort(key=lambda d: d["decided_at"], reverse=True)

    tp = eval_tally["true_positive"]
    tn = eval_tally["true_negative"]
    fp = eval_tally["false_positive"]
    fn = eval_tally["false_negative"]
    deferred = eval_tally["deferred"]
    evaluated_count = tp + tn + fp + fn

    accuracy = round((tp + tn) / evaluated_count, 4) if evaluated_count else None
    fn_rate = round(fn / evaluated_count, 4) if evaluated_count else None
    deferral_rate = round(deferred / (evaluated_count + deferred), 4) if (evaluated_count + deferred) else None

    logger.info("result: sample=%d accuracy=%s fn_rate=%s [typology=%s]",
                len(matched_decisions), accuracy, fn_rate, typology)
    
    # Strip decided_at from the final payload to save tokens
    for d in recent_feedback:
        d.pop("decided_at", None)

    return {
        "typology": typology,
        "sample_size": len(matched_decisions),
        "accuracy": accuracy,
        "fn_rate": fn_rate,
        "deferral_rate": deferral_rate,
        "eval_counts": {k: v for k, v in eval_tally.items() if v > 0},
        "quality_counts": dict(reasoning_quality_counts),
        "recent_decisions": matched_decisions[:5],
        "recent_feedback": recent_feedback[:5],
    }


def decisions_for_customer(customer_id: str, days: int = 30) -> dict:
    logger.info("decisions_for_customer [customer_id=%s days=%d]", customer_id, days)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

    try:
        customer_spans = query_spans_by_input_content(customer_id, span_kind=LLM_SPAN_KIND)
        logger.info("fetched %d spans for customer", len(customer_spans))
    except Exception as exc:
        logger.error("Phoenix unavailable: %s", exc)
        return {"customer_id": customer_id, "decision_count": 0, "note": f"Phoenix unavailable: {exc}"}

    matched_decisions = []
    skipped_old = 0

    for span in customer_spans:
        input_text = str(span.get("attributes.input.value", ""))
        # double-encoded JSON in input: \"customer_id\": \"C101\"
        if f'\\"customer_id\\": \\"{customer_id}\\"' not in input_text:
            continue
        decided_at = str(span.get("start_time", ""))
        if decided_at and decided_at < cutoff:
            skipped_old += 1
            continue
        decision = _parse_outcome_and_confidence(span)
        if not decision:
            continue
        matched_decisions.append({
            "alert_id": parse_alert_id(input_text),
            "outcome": decision["outcome"],
            "decided_at": decided_at,
            "amount": parse_amount(input_text),
        })

    logger.info("matched=%d skipped_old=%d [customer_id=%s]", len(matched_decisions), skipped_old, customer_id)

    all_outcomes = [d["outcome"] for d in matched_decisions]
    if not all_outcomes:
        routing_consistency = "no_prior_decisions"
    elif len(set(all_outcomes)) == 1:
        routing_consistency = "consistent"
    else:
        routing_consistency = "mixed"

    return {
        "customer_id": customer_id,
        "decision_count": len(matched_decisions),
        "outcomes": matched_decisions,
        "prior_routing_consistency": routing_consistency,
    }


def recent_calibration_stats(typology: str) -> dict:
    logger.info("recent_calibration_stats [typology=%s]", typology)
    try:
        decision_spans = get_decision_spans_by_typology(typology)
        logger.info("fetched %d decision spans", len(decision_spans))
    except Exception as exc:
        logger.error("Phoenix unavailable: %s", exc)
        return {"typology": typology, "sample_size": 0, "calibration_gap": None, "note": f"Phoenix unavailable: {exc}"}

    # confidence_band -> {confidence_sum, correct_count, total_count}
    band_stats: dict[str, dict] = {}

    for span in decision_spans:
        if not _matches_typology(span, typology):
            continue
        eval_outcome = span.get("annotations.eval_outcome")
        if eval_outcome in (None, "deferred"):
            continue
        decision = _parse_outcome_and_confidence(span)
        if not decision or decision["confidence"] is None:
            continue

        confidence = float(decision["confidence"])
        is_correct = 1 if eval_outcome in ("true_positive", "true_negative") else 0
        band = _confidence_band(confidence)
        stats = band_stats.setdefault(band, {"confidence_sum": 0.0, "correct_count": 0, "total_count": 0})
        stats["confidence_sum"] += confidence
        stats["correct_count"] += is_correct
        stats["total_count"] += 1

    total_evaluated = sum(s["total_count"] for s in band_stats.values())
    if total_evaluated == 0:
        return {"typology": typology, "sample_size": 0, "calibration_gap": None, "note": "no_eval_data"}

    mean_confidence = sum(s["confidence_sum"] for s in band_stats.values()) / total_evaluated
    actual_accuracy = sum(s["correct_count"] for s in band_stats.values()) / total_evaluated
    calibration_gap = round(mean_confidence - actual_accuracy, 4)

    per_band = [
        {
            "band": band,
            "n": stats["total_count"],
            "mean_confidence": round(stats["confidence_sum"] / stats["total_count"], 4),
            "accuracy": round(stats["correct_count"] / stats["total_count"], 4),
            "gap": round(stats["confidence_sum"] / stats["total_count"] - stats["correct_count"] / stats["total_count"], 4),
        }
        for band, stats in band_stats.items()
    ]

    logger.info("result: n=%d mean_conf=%.3f accuracy=%.3f gap=%+.3f [typology=%s]",
                total_evaluated, mean_confidence, actual_accuracy, calibration_gap, typology)
    return {
        "typology": typology,
        "sample_size": total_evaluated,
        "claimed_avg_confidence": round(mean_confidence, 4),
        "actual_accuracy": round(actual_accuracy, 4),
        "calibration_gap": calibration_gap,
        "per_band": per_band,
    }


def current_drift_signal(typology: str) -> dict:
    logger.info("current_drift_signal [typology=%s]", typology)
    try:
        decision_spans = get_decision_spans_by_typology(typology)
        logger.info("fetched %d decision spans", len(decision_spans))
    except Exception as exc:
        logger.error("Phoenix unavailable: %s", exc)
        return {"typology": typology, "drift_detected": False, "note": f"Phoenix unavailable: {exc}"}

    evaluated_decisions = []
    for span in decision_spans:
        if not _matches_typology(span, typology):
            continue
        eval_outcome = span.get("annotations.eval_outcome")
        if eval_outcome in (None, "deferred"):
            continue
        evaluated_decisions.append({
            "eval_outcome": eval_outcome,
            "decided_at": str(span.get("start_time", "")),
        })

    evaluated_decisions.sort(key=lambda d: d["decided_at"], reverse=True)
    recent_window = evaluated_decisions[:200]
    baseline_window = evaluated_decisions[200:400]

    def error_rates(window: list) -> tuple[float, float, int]:
        count = len(window)
        if not count:
            return 0.0, 0.0, 0
        fp_rate = sum(1 for d in window if d["eval_outcome"] == "false_positive") / count
        fn_rate = sum(1 for d in window if d["eval_outcome"] == "false_negative") / count
        return fp_rate, fn_rate, count

    recent_fp_rate, recent_fn_rate, recent_count = error_rates(recent_window)
    baseline_fp_rate, baseline_fn_rate, baseline_count = error_rates(baseline_window)

    logger.info("windows: recent=%d baseline=%d [typology=%s]", recent_count, baseline_count, typology)

    if recent_count < 30 or baseline_count < 30:
        return {
            "typology": typology,
            "drift_detected": False,
            "current_fp_rate": round(recent_fp_rate, 4),
            "current_fn_rate": round(recent_fn_rate, 4),
            "baseline_fp_rate": round(baseline_fp_rate, 4),
            "baseline_fn_rate": round(baseline_fn_rate, 4),
            "fp_change_pct": 0.0,
            "fn_change_pct": 0.0,
            "note": "insufficient_data",
        }

    fp_change_pct = ((recent_fp_rate - baseline_fp_rate) / baseline_fp_rate * 100) if baseline_fp_rate > 0 else 0.0
    fn_change_pct = ((recent_fn_rate - baseline_fn_rate) / baseline_fn_rate * 100) if baseline_fn_rate > 0 else 0.0
    drift_detected = abs(fp_change_pct) > 20 or abs(fn_change_pct) > 20

    logger.info("drift=%s fp_change=%.1f%% fn_change=%.1f%% [typology=%s]",
                drift_detected, fp_change_pct, fn_change_pct, typology)
    return {
        "typology": typology,
        "drift_detected": drift_detected,
        "current_fp_rate": round(recent_fp_rate, 4),
        "current_fn_rate": round(recent_fn_rate, 4),
        "baseline_fp_rate": round(baseline_fp_rate, 4),
        "baseline_fn_rate": round(baseline_fn_rate, 4),
        "fp_change_pct": round(fp_change_pct, 2),
        "fn_change_pct": round(fn_change_pct, 2),
    }
