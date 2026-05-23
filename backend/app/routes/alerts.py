from fastapi import APIRouter
from app.models import Alert

router = APIRouter()

# TODO: revisit — swap for DB query when persistence lands
_mock = [
    Alert(id="a1", customer_id="c100", amount=42000.00, counterparty="Shell Co Ltd", typology="layering", status="pending"),
    Alert(id="a2", customer_id="c101", amount=9800.00, counterparty="Quick Cash LLC", typology="structuring", status="pending"),
    Alert(id="a3", customer_id="c102", amount=150000.00, counterparty="Overseas Holdings", typology="rapid_movement", status="pending"),
]


@router.get("/alerts")
def get_alerts() -> list[Alert]:
    return _mock
