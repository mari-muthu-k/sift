import os
from ..log import logger
from phoenix.client import Client
from pandas import DataFrame

PHOENIX_PROJECT = os.getenv("PHOENIX_PROJECT_NAME", "Sift")
PHOENIX_AGENT_SPAN_NAME = "sift_aml_triage"

BACKEND_URL = os.getenv("SIFT_BACKEND_URL")

logger.info("Initializing Phoenix client for project=%s", PHOENIX_PROJECT)

def get_client():
    try : 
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

def get_agent_spans_by_name(name:str) -> list[dict]:
    df = get_client().spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT)
    if df is None or df.empty:
        return []
    if "name" not in df.columns:
        logger.warning("No name column in spans dataframe")
        return []
    df = df[df["name"] == name]
    return df.to_dict(orient="records")

def get_agent_spans_like_name(name:str) -> list[dict]:
    df = get_client().spans.get_spans_dataframe(project_identifier=PHOENIX_PROJECT)
    if df is None or df.empty:
        return []
    if "name" not in df.columns:
        logger.warning("No name column in spans dataframe")
        return []
    df = df.filter(like=name, axis=0)
    return df.to_dict(orient="records")