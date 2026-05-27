import hashlib

# TODO: replace with real lookups before production

_SANCTIONS_KEYWORDS = {"shell", "holdings"}
_SANCTIONS_COUNTRIES = {"KY", "PA", "VG", "MT"}

_HIGH_RISK_COUNTRIES = {"KY", "PA", "VG", "MT", "BZ", "SC", "CY", "AE", "NG", "CO", "IR", "KP", "SY"}
_COUNTRY_POOL = ["US", "GB", "DE", "FR", "CA", "AU", "JP", "SG", "CH", "NL"]


def check_sanctions(counterparty: str, country: str) -> dict:
    """
    Screen a counterparty name and country against AML sanctions and risk indicators.
    Returns whether the counterparty is flagged and the reason.
    """
    lower = counterparty.lower()
    hits = []

    for kw in _SANCTIONS_KEYWORDS:
        if kw in lower:
            hits.append(f"counterparty name contains '{kw}'")

    if country in _SANCTIONS_COUNTRIES:
        hits.append(f"country {country} is in the elevated-risk jurisdiction list")

    if hits:
        return {"is_sanctioned": True, "reason": "; ".join(hits)}
    return {"is_sanctioned": False, "reason": "no sanctions or keyword matches found"}


def get_customer_baseline(customer_id: str) -> dict:
    """
    Return the customer's typical transaction profile derived from their history.
    Includes average transaction amount, typical number of distinct counterparties, and common destination countries.
    """
    h = int(hashlib.md5(customer_id.encode()).hexdigest(), 16)
    average_amount = round(5000.0 + (h % 95000), 2)
    typical_counterparty_count = 3 + (h % 18)
    seen = set()
    common_countries = []
    for i in range(5):
        c = _COUNTRY_POOL[(h >> (i * 4)) % len(_COUNTRY_POOL)]
        if c not in seen:
            seen.add(c)
            common_countries.append(c)
        if len(common_countries) == 3:
            break

    return {
        "average_amount": average_amount,
        "typical_counterparty_count": typical_counterparty_count,
        "common_countries": common_countries,
    }


def assess_counterparty_risk(counterparty: str, country: str) -> dict:
    """
    Evaluate the structural and jurisdictional risk of a counterparty.
    Returns a risk score between 0 and 1 and a list of contributing factors.
    """
    risk_score = 0.1
    factors = []

    if country in _HIGH_RISK_COUNTRIES:
        risk_score += 0.4
        factors.append(f"{country} is a high-risk or secrecy jurisdiction")

    lower = counterparty.lower()
    if "shell" in lower:
        risk_score += 0.35
        factors.append("name contains 'shell' — common marker of nominee or pass-through structures")
    if "holdings" in lower:
        risk_score += 0.2
        factors.append("name contains 'holdings' — often associated with opaque ownership layers")
    if "capital" in lower or "finance" in lower or "global" in lower:
        risk_score += 0.05
        factors.append("generic financial name with no industry-specific identifiers")

    if not factors:
        factors.append("no elevated structural or jurisdictional risk factors detected")

    return {"risk_score": round(min(risk_score, 1.0), 3), "factors": factors}


def analyze_pattern(customer_id: str, amount: float, typology: str) -> dict:
    """
    Assess whether the transaction amount and typology match a known high-risk AML pattern.
    Returns a severity score between 0 and 1 and a plain-language note explaining the finding.
    """
    if typology == "structuring" and 9000 <= amount <= 9999:
        return {
            "pattern_severity": 0.85,
            "notes": (
                f"Amount ${amount:,.2f} falls in the $9,000–$9,999 band. "
                "This cluster is strongly associated with deliberate avoidance of the $10,000 CTR reporting threshold. "
                "Threshold-avoidance structuring is a primary red flag."
            ),
        }

    if typology == "smurfing" and amount < 5000:
        return {
            "pattern_severity": 0.65,
            "notes": (
                f"Amount ${amount:,.2f} is well below CTR threshold. "
                "Isolated sub-$5,000 transfers are consistent with smurfing when part of a coordinated pattern across accounts."
            ),
        }

    if typology == "layering" and amount >= 50000:
        return {
            "pattern_severity": 0.70,
            "notes": (
                f"Amount ${amount:,.2f} is in the high-value band for layering alerts. "
                "Large cross-border payments with unclear commercial purpose are a core layering indicator."
            ),
        }

    if typology == "shell_company" and amount >= 100000:
        return {
            "pattern_severity": 0.75,
            "notes": (
                f"Amount ${amount:,.2f} is disproportionately large relative to typical shell company activity. "
                "High-value payments to entities with no verifiable business purpose require close scrutiny."
            ),
        }

    return {
        "pattern_severity": 0.25,
        "notes": (
            f"Amount ${amount:,.2f} with typology '{typology}' does not match a high-severity pattern profile. "
            "Assess on the merits of counterparty and customer baseline data."
        ),
    }
