import os
import asyncio
from concurrent.futures import ThreadPoolExecutor
from log import logger
from phoenix.client import Client
from phoenix.client.types.spans import SpanQuery

PHOENIX_PROJECT = os.getenv("PHOENIX_PROJECT_NAME", "Sift")
_executor = ThreadPoolExecutor(max_workers=2)


def get_client() -> Client | None:
    endpoint = os.getenv("PHOENIX_COLLECTOR_ENDPOINT")
    if not endpoint:
        return None
    return Client(
        api_key=os.getenv("PHOENIX_API_KEY"),
        base_url=endpoint,
    )


def annotate_sync(decision_id: str, quality: str) -> None:
    client = get_client()
    if client is None:
        logger.warning("PHOENIX_COLLECTOR_ENDPOINT not set — skipping annotation")
        return

    query = SpanQuery().where(f"'{decision_id}' in input.value")
    df = client.spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT, query=query)

    if df is None or df.empty:
        logger.warning("No Phoenix spans found for decision_id=%s", decision_id)
        return

    # prefer root span (no parent_id)
    parent_col = "parent_id" if "parent_id" in df.columns else None
    root_df = df[df[parent_col].isna()] if parent_col else df
    row = root_df.iloc[0] if not root_df.empty else df.iloc[0]

    span_id = row.get("context.span_id") or row.get("span_id")
    if not span_id:
        logger.warning("Could not resolve span_id for decision_id=%s", decision_id)
        return

    client.spans.add_span_annotation(
        span_id=span_id,
        annotation_name="reasoning_quality",
        annotator_kind="HUMAN",
        label=quality
    )

    logger.info(
        "Annotated span %s (decision_id=%s) with reasoning_quality=%s",
        span_id, decision_id, quality,
    )


async def annotate_reasoning_quality(decision_id: str, quality: str) -> None:
    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(_executor, annotate_sync, decision_id, quality)
    except Exception as exc:
        logger.error("Phoenix annotation error: %s", exc)
