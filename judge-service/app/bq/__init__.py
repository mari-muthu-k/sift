import logging
import os

from google.cloud import bigquery

logger = logging.getLogger(__name__)
_client: bigquery.Client | None = None


def _bq() -> bigquery.Client:
    global _client
    if _client is None:
        _client = bigquery.Client(project=os.environ["GOOGLE_CLOUD_PROJECT"])
    return _client


def _run(sql: str, params: list) -> list:
    job = _bq().query(sql, job_config=bigquery.QueryJobConfig(query_parameters=params))
    return list(job.result())


def lookup(typology: str, country: str, ratio: float) -> dict:
    """Return comparable-case stats from eval_ground_truth. Never raises — fail-open."""
    try:
        return _internal_lookup(typology, country, ratio)
    except Exception as exc:
        logger.error("bq lookup failed: %s", exc)
        return {"positives": 0, "n": 0, "laundering_rate": 0.5, "tier": "lookup_failed", "exact": False}


def _internal_lookup(typology: str, country: str, ratio: float) -> dict:
    project = os.environ["GOOGLE_CLOUD_PROJECT"]
    table = f"`{project}.sift.eval_ground_truth`"

    base_where = "typology = @typology AND is_laundering IS NOT NULL"
    base_params = [bigquery.ScalarQueryParameter("typology", "STRING", typology)]

    tiers = [
        (
            "tier1",
            f"{base_where} AND counterparty_country = @country AND baseline_ratio BETWEEN @lo AND @hi",
            base_params + [
                bigquery.ScalarQueryParameter("country", "STRING", country),
                bigquery.ScalarQueryParameter("lo", "FLOAT64", ratio * 0.5),
                bigquery.ScalarQueryParameter("hi", "FLOAT64", ratio * 1.5),
            ],
        ),
        (
            "tier2",
            f"{base_where} AND baseline_ratio BETWEEN @lo AND @hi",
            base_params + [
                bigquery.ScalarQueryParameter("lo", "FLOAT64", ratio * 0.5),
                bigquery.ScalarQueryParameter("hi", "FLOAT64", ratio * 1.5),
            ],
        ),
        (
            "tier3",
            base_where,
            base_params,
        ),
    ]

    last: dict | None = None
    for tier_name, where, params in tiers:
        sql = f"""
            SELECT
                COUNTIF(is_laundering) AS positives,
                COUNT(*) AS n,
                SAFE_DIVIDE(COUNTIF(is_laundering), COUNT(*)) AS laundering_rate
            FROM {table}
            WHERE {where}
        """
        try:
            rows = _run(sql, params)
        except Exception as exc:
            logger.warning("bq query failed at %s: %s", tier_name, exc)
            continue

        if not rows:
            continue
        r = rows[0]
        n = r.n or 0
        last = {
            "positives": r.positives or 0,
            "n": n,
            "laundering_rate": float(r.laundering_rate or 0.0),
            "tier": tier_name,
            "exact": False,
        }
        if n >= 30:
            return last

    if last and last["n"] > 0:
        return last
    return {"positives": 0, "n": 0, "laundering_rate": 0.5, "tier": "insufficient_data", "exact": False}
