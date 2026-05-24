from pydantic import BaseModel
from datetime import datetime

class Alert(BaseModel):
    id: str
    customer_id: str
    amount: float
    counterparty: str
    counterparty_country: str
    typology: str
    raised_at: datetime
    customer_baseline_avg: float
    status: str