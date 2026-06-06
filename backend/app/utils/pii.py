import hashlib
import hmac
import os

SALT = os.getenv("PII_TOKENSALT", "dev-salt-change-in-prod")

# TODO: move this registry to a Firestore collection (pii_tokens) keyed by token
registry: dict[str, str] = {}


def tokenize_customer(customer_id: str) -> str:
    token = "cust_" + hmac.new(
        SALT.encode(), customer_id.encode(), hashlib.sha256
    ).hexdigest()[:12]
    registry[token] = customer_id
    return token


def detokenize(token: str) -> str | None:
    return registry.get(token)


def redact_alert_for_agent(alert: dict) -> dict:
    redacted = dict(alert)
    if "customer_id" in redacted:
        redacted["customer_id"] = tokenize_customer(str(redacted["customer_id"]))
    return redacted
