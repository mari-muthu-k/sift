import os
from datetime import datetime, timedelta, timezone
from ..log import logger
from phoenix.client import Client
from phoenix.client.types.spans import SpanQuery
from pandas import DataFrame
from ..utils.alert import df_to_records

PHOENIX_PROJECT = os.getenv("PHOENIX_PROJECT_NAME", "Sift")
PHOENIX_AGENT_SPAN_NAME = "sift_aml_triage"

BACKEND_URL = os.getenv("SIFT_BACKEND_URL")

logger.info("Initializing Phoenix client for project=%s", PHOENIX_PROJECT)

def get_client():
    try :
      if not os.getenv("PHOENIX_COLLECTOR_ENDPOINT") or not os.getenv("PHOENIX_API_KEY"):
        raise ValueError("Phoenix API key and collector endpoint must be set in environment variables.")
      phoenix_client = Client(
        api_key=os.getenv("PHOENIX_API_KEY"),
        base_url=os.getenv("PHOENIX_COLLECTOR_ENDPOINT"),
       )
      return phoenix_client
    except Exception as e:
        logger.error(e)
        raise e
        
def get_agent_spans() -> DataFrame:
    df = get_client().spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT)
    if df is None or df.empty:
        return []
    return df


def query_spans_by_kind(kind: str) -> list[dict]:
    """Return spans matching a specific span_kind (e.g. 'LLM', 'CHAIN', 'TOOL')."""
    logger.info("query_spans_by_kind [kind=%s project=%s]", kind, PHOENIX_PROJECT)
    query = SpanQuery().where(f"span_kind == '{kind}'")
    df = get_client().spans.get_spans_dataframe(
        project_identifier=PHOENIX_PROJECT, query=query
    )
    records = df_to_records(df)
    logger.info("query_spans_by_kind returned %d spans [kind=%s]", len(records), kind)
    return records

def query_spans_by_name(name: str, exact: bool = True) -> list[dict]:
    """Return spans by name. Use exact=False for a substring match."""
    logger.info("query_spans_by_name [name=%s exact=%s project=%s]", name, exact, PHOENIX_PROJECT)
    if exact:
        condition = f"name == '{name}'"
    else:
        condition = f"'{name}' in name"
    query = SpanQuery().where(condition)
    df = get_client().spans.get_spans_dataframe(
        project_identifier=PHOENIX_PROJECT, query=query
    )
    records = df_to_records(df)
    logger.info("query_spans_by_name returned %d spans [name=%s exact=%s]", len(records), name, exact)
    return records


def query_recent_spans(hours: int = 24, span_kind: str | None = None) -> list[dict]:
    """Return spans from the last *hours* hours, optionally filtered by kind."""
    logger.info(
        "query_recent_spans [hours=%d span_kind=%s project=%s]", hours, span_kind, PHOENIX_PROJECT
    )
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    query = SpanQuery().where(f"span_kind == '{span_kind}'") if span_kind else None
    df = get_client().spans.get_spans_dataframe(
        project_identifier=PHOENIX_PROJECT,
        query=query,
        start_time=cutoff,
    )
    records = df_to_records(df)
    logger.info(
        "query_recent_spans returned %d spans [hours=%d span_kind=%s]",
        len(records), hours, span_kind,
    )
    return records


def query_spans_by_input_content(search_text: str, span_kind: str | None = None) -> list[dict]:
    """Return spans whose input.value contains search_text, optionally filtered by kind."""
    logger.info(
        "query_spans_by_input_content [search_text=%r span_kind=%s project=%s]",
        search_text, span_kind, PHOENIX_PROJECT,
    )
    condition = f"'{search_text}' in input.value"
    if span_kind:
        condition += f" and span_kind == '{span_kind}'"

    query = SpanQuery().where(condition)
    df = get_client().spans.get_spans_dataframe(
        project_identifier=PHOENIX_PROJECT, query=query
    )
    records = df_to_records(df)
    logger.info(
        "query_spans_by_input_content returned %d spans [search_text=%r span_kind=%s]",
        len(records), search_text, span_kind,
    )
    return records

def query_spans_by_custom_query(custom_query: str) -> list[dict]:
    """Return spans matching an arbitrary SpanQuery DSL condition string."""
    logger.info("query_spans_by_custom_query [custom_query=%r project=%s]", custom_query, PHOENIX_PROJECT)
    query = SpanQuery().where(custom_query)
    df = get_client().spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT, query=query)
    records = df_to_records(df)
    logger.info("query_spans_by_custom_query returned %d spans", len(records))
    return records


def get_decision_spans() -> list[dict]:
    """Return all final-decision LLM spans — the call_llm span that emits outcome + confidence."""
    logger.info("get_decision_spans [project=%s]", PHOENIX_PROJECT)
    query = SpanQuery().where(
        "span_kind == 'llm' and 'confidence' in output.value and 'outcome' in output.value"
    )
    df = get_client().spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT, query=query)
    spans = df_to_records(df)
    logger.info("get_decision_spans returned %d spans", len(spans))
    return spans

def get_decision_spans_by_typology(typology: str) -> list[dict]:
    """Return all final-decision LLM spans for the given typology — the call_llm span that emits outcome + confidence."""
    logger.info("get_decision_spans_by_typology [project=%s]", PHOENIX_PROJECT)
    query = SpanQuery().where(
        "span_kind == 'llm' and '"+typology+"' in input.value and 'confidence' in output.value and 'outcome' in output.value"
    )
    df = get_client().spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT, query=query)
    spans = df_to_records(df)
    logger.info("get_decision_spans_by_typology returned %d spans", len(spans))
    return spans