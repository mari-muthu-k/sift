import os
import time
import asyncio
from concurrent.futures import ThreadPoolExecutor
from log import logger
from phoenix.client import Client
from phoenix.client.types.spans import SpanQuery

PHOENIX_PROJECT = os.getenv("PHOENIX_PROJECT_NAME", "Sift")
_executor = ThreadPoolExecutor(max_workers=4)


def client() -> Client | None:
    endpoint = os.getenv("PHOENIX_COLLECTOR_ENDPOINT")
    if not endpoint:
        return None
    return Client(
        api_key=os.getenv("PHOENIX_API_KEY"),
        base_url=endpoint,
    )


def resolve(client: Client, decision_id: str, retries: int = 4, backoff: float = 3.0) -> str | None:
    """Find the final call_llm span for decision_id. Retries to handle exporter lag."""
    query = SpanQuery().where(
        f"'{decision_id}' in input.value"
        f" and span_kind == 'llm'"
        f" and 'confidence' in output.value"
        f" and 'outcome' in output.value"
    )
    for attempt in range(retries):
        df = client.spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT, query=query)
        if df is not None and not df.empty:
            row = df.iloc[0]
            return row.get("context.span_id") or row.get("span_id")
        if attempt < retries - 1:
            time.sleep(backoff)
    logger.warning("span not found for decision_id=%s after %d attempts", decision_id, retries)
    return None


def annotate_span_id(
    c: Client,
    span_id: str,
    name: str,
    label: str | None = None,
    explanation: str | None = None,
    annotator_kind: str = "HUMAN",
) -> None:
    c.spans.add_span_annotation(
        span_id=span_id,
        annotation_name=name,
        label=label,
        annotator_kind=annotator_kind,
        explanation=explanation,
    )
    logger.info("annotated span=%s name=%s label=%r annotator=%s", span_id, name, label, annotator_kind)


def annotate(
    decision_id: str,
    name: str,
    label: str | None = None,
    explanation: str | None = None,
    annotator_kind: str = "HUMAN",
    span_id: str | None = None,
) -> None:
    c = client()
    if c is None:
        logger.warning("PHOENIX_COLLECTOR_ENDPOINT not set — skipping %s annotation", name)
        return

    if span_id:
        annotate_span_id(c, span_id, name, label=label, explanation=explanation, annotator_kind=annotator_kind)
        return

    resolved = resolve(c, decision_id)
    if not resolved:
        return
    annotate_span_id(c, resolved, name, label=label, explanation=explanation, annotator_kind=annotator_kind)

def fetch_span(span_id: str) -> dict | None:
    client = client()
    if client is None:
        return None
    try:
        query = SpanQuery().where(f"context.span_id == '{span_id}'")
        df = client.spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT, query=query)
        if df is None or df.empty:
            return None
        row = df.astype(str).iloc[0].to_dict()
        return {k: (None if v in ("nan", "<NA>", "None", "") else v) for k, v in row.items()}
    except Exception:
        logger.exception("consolidation: span fetch failed [span_id=%s]", span_id)
        return None


# --- sync, safe to pass directly to BackgroundTasks ---

def bg_reasoning_quality(decision_id: str, quality: str, span_id: str | None = None) -> None:
    try:
        annotate(decision_id, "reasoning_quality", label=quality, span_id=span_id)
    except Exception as exc:
        logger.error("reasoning_quality annotation failed: %s", exc)


def bg_eval_outcome(decision_id: str, label: str, span_id: str | None = None) -> None:
    try:
        annotate(decision_id, "eval_outcome", label=label, annotator_kind="CODE", span_id=span_id)
    except Exception as exc:
        logger.error("eval_outcome annotation failed: %s", exc)


def bg_rationale(decision_id: str, text: str, span_id: str | None = None) -> None:
    try:
        annotate(decision_id, "disposition_rationale", explanation=text, span_id=span_id)
    except Exception as exc:
        logger.error("disposition_rationale annotation failed: %s", exc)


# --- async wrapper for the /annotate endpoint ---

async def annotate_reasoning_quality(decision_id: str, quality: str, span_id: str | None = None) -> None:
    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(_executor, bg_reasoning_quality, decision_id, quality, span_id)
    except Exception as exc:
        logger.error("Phoenix annotation error: %s", exc)


# --- judge verdict annotations (annotator_kind=LLM, called from background tasks) ---

def bg_judge_eval_outcome(decision_id: str, label: str, span_id: str | None = None) -> None:
    try:
        annotate(decision_id, "eval_outcome", label=label, annotator_kind="LLM", span_id=span_id)
    except Exception as exc:
        logger.error("judge eval_outcome annotation failed: %s", exc)


def bg_judge_reasoning_quality(decision_id: str, label: str, explanation: str, span_id: str | None = None) -> None:
    try:
        annotate(decision_id, "reasoning_quality", label=label, explanation=explanation, annotator_kind="LLM", span_id=span_id)
    except Exception as exc:
        logger.error("judge reasoning_quality annotation failed: %s", exc)
