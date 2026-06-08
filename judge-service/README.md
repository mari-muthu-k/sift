# Sift Judge Service

A standalone FastAPI service that evaluates the core AML triage agent's decisions against BigQuery ground truth. It runs independently of the main agent — the backend calls it as a background task after every decision, then writes the verdict to Phoenix as LLM annotations.

---

## Architecture

```
Backend (decisions.py)
    │
    ├── POST /judge  ──►  Judge Service (FastAPI)
    │                          │
    │                          ├── ADK Agent (Gemini 2.5 Flash)
    │                          │       │
    │                          │       └── lookup_ground_truth()  ──►  BigQuery
    │                          │               sift-497516.sift.eval_ground_truth
    │                          │
    │                          └── Python (eval.py)
    │                                  expected_outcome()
    │                                  eval_outcome()
    │
    └── Phoenix  ◄──  bg_judge_eval_outcome()
                      bg_judge_reasoning_quality()
```

The judge has **no Phoenix dependency**. The backend owns all annotation writes.

---

## Request / Response

### POST `/judge`

**Request**
```json
{
  "alert": {
    "id": "alert-123",
    "amount": 45000.0,
    "counterparty": "Acme Ltd",
    "counterparty_country": "NG",
    "typology": "layering",
    "customer_baseline_avg": 5000.0
  },
  "decision": {
    "outcome": "auto_escalate",
    "confidence": 0.87,
    "reasoning": ["Amount is 9x customer baseline", "Counterparty in high-risk jurisdiction"],
    "mcp_queries": []
  }
}
```

**Response**
```json
{
  "eval_outcome": "true_positive",
  "reasoning_quality": "strong",
  "expected_outcome": "auto_escalate",
  "ground_truth_basis": "tier=tier1, n=42, laundering_rate=0.81",
  "rationale": "The agent correctly identified the baseline ratio and counterparty risk as decisive signals. MCP queries were used substantively rather than decoratively."
}
```

---

## Key Concepts

### 1. Baseline Ratio

Every alert carries a `baseline_ratio` that normalises the transaction amount against what is typical for that customer:

```
baseline_ratio = amount / max(customer_baseline_avg, 1)
```

A ratio of 9.0 means the transaction is 9× the customer's average. This is the primary sizing signal for AML — the absolute amount matters less than how anomalous it is for that specific customer.

---

### 2. BigQuery Ground Truth — Three-Tier Lookup

The table `sift-497516.sift.eval_ground_truth` contains historically labeled AML cases. For each incoming alert the judge queries it to find statistically comparable past cases and compute an empirical laundering rate.

The lookup cascades from most-specific to broadest, stopping as soon as it finds **n ≥ 30** comparable cases (the statistical confidence threshold):

#### Tier 1 — Typology + Country + Ratio band
```sql
SELECT
    COUNTIF(is_laundering) AS positives,
    COUNT(*)               AS n,
    SAFE_DIVIDE(COUNTIF(is_laundering), COUNT(*)) AS laundering_rate
FROM `sift-497516.sift.eval_ground_truth`
WHERE typology            = @typology
  AND counterparty_country = @country
  AND baseline_ratio       BETWEEN @lo AND @hi   -- ratio × 0.5  to  ratio × 1.5
  AND is_laundering IS NOT NULL
```

Strongest signal. Matches on fraud pattern + geography + similar transaction size relative to customer baseline.

#### Tier 2 — Typology + Ratio band (drop country)
```sql
WHERE typology      = @typology
  AND baseline_ratio BETWEEN @lo AND @hi
  AND is_laundering IS NOT NULL
```

Used when the country bucket is too sparse. Still anchored on typology and proportional amount.

#### Tier 3 — Typology only
```sql
WHERE typology    = @typology
  AND is_laundering IS NOT NULL
```

Broadest fallback. Answers: "how often does this fraud pattern result in confirmed laundering, regardless of geography or amount?"

#### Ratio band formula

```
lo = current_ratio × 0.5
hi = current_ratio × 1.5
```

This creates a ±50% window around the alert's baseline ratio, grouping cases with similar transaction-to-baseline proportions.

#### Fail-open defaults

| Situation | `laundering_rate` returned | `tier` |
|---|---|---|
| BQ query throws | 0.5 | `lookup_failed` |
| All tiers return 0 rows | 0.5 | `insufficient_data` |
| Tiers exhausted, n < 30 | best available rate | last non-empty tier |
| n ≥ 30 found | computed rate | tier that matched |

`laundering_rate = 0.5` is the conservative fail-open — it sits on the escalation boundary so the judge never silently assumes a case is clean when data is missing.

---

### 3. Expected Outcome

After the BQ lookup the empirical `laundering_rate` is converted to a binary expected outcome:

```python
def expected_outcome(laundering_rate: float) -> str:
    return "auto_escalate" if laundering_rate >= 0.5 else "auto_clear"
```

The threshold of **0.5** means: if comparable historical cases were laundering more than half the time, the statistically correct call is to escalate.

> This threshold is intentionally conservative and should be tuned against recall/precision trade-offs for your production risk appetite.

---

### 4. Eval Outcome — Confusion Matrix

The triage agent's actual decision is compared against the expected outcome to produce a standard ML confusion matrix label:

```python
def eval_outcome(decision_outcome: str, expected: str) -> str:
    predicted_positive = decision_outcome in ("auto_escalate", "uncertain")
    ground_truth_positive = expected == "auto_escalate"
    ...
```

| Decision | Expected | `eval_outcome` | Meaning |
|---|---|---|---|
| `auto_escalate` | `auto_escalate` | `true_positive` | Correctly caught laundering |
| `auto_escalate` | `auto_clear` | `false_positive` | Escalated a clean case |
| `auto_clear` | `auto_escalate` | `false_negative` | Missed laundering — worst outcome |
| `auto_clear` | `auto_clear` | `true_negative` | Correctly cleared clean case |

`auto_escalate` and `uncertain` both count as **predicted positive** (funds not released), which is the safe-side treatment of uncertain cases.

---

### 5. Reasoning Quality — LLM Rubric

The ADK agent (Gemini 2.5 Flash) reads the alert, the decision, and the BQ ground truth, then grades the reasoning quality independently of whether the decision was correct. A correct decision can still have weak reasoning, and vice versa.

| Grade | Criteria |
|---|---|
| `strong` | Names the decisive signals (baseline ratio, typology pattern, counterparty risk/country), internally consistent; MCP queries used substantively rather than decoratively |
| `weak` | Defensible conclusion but thin, partly inconsistent, or skips a salient available signal |
| `insufficient_evidence` | Does not support the stated outcome, or agent skipped key signals entirely |

This separation matters because it lets you track two independent failure modes: **decision accuracy** (eval_outcome) and **reasoning quality** — an agent can get lucky with `true_positive` while still having `weak` reasoning that will fail on the next edge case.

---

### 6. ADK Agent Flow

```
User message (alert + decision JSON)
    │
    ▼
Gemini 2.5 Flash
    │
    ├── calls lookup_ground_truth(typology, country, ratio)
    │       │
    │       ├── queries BigQuery (3-tier fallback)
    │       └── writes result to session state["gt_result"]
    │
    └── produces FormatterOutput { reasoning_quality, rationale }
            written to session state["judge_result"]

Python handler reads both keys from session state and assembles JudgeResponse.
```

The agent uses `output_schema=FormatterOutput` to enforce structured JSON output on the final response while still being allowed to call tools during the reasoning loop. `eval_outcome` and `expected_outcome` are computed in Python (not by the LLM) to keep them deterministic.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GOOGLE_CLOUD_PROJECT` | Yes | GCP project containing `sift.eval_ground_truth` — use `sift-497516` |
| `GOOGLE_APPLICATION_CREDENTIALS` | Local dev | Path to service account JSON (mount via `./credentials`) |
| `GOOGLE_GENAI_USE_VERTEXAI` | Cloud Run | Set to `1` to use Vertex AI ADC auth instead of API key |

---

## Local Development

The judge-service connects directly to the real BigQuery project (`sift-497516`). There is no local emulator.

```bash
docker compose up judge-service
```

Your `credentials/` directory must contain a service account key with BigQuery read access to `sift-497516.sift.eval_ground_truth`.

---

## Deployment

The service is deployed to Cloud Run as part of the standard `deploy-services.yml` GitHub Actions pipeline. The `cloudbuild.yaml` deploys the judge-service first and injects its URL into the backend as `JUDGE_SERVICE_URL`.
