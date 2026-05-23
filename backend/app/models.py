from pydantic import BaseModel


class Alert(BaseModel):
    id: str
    customer_id: str
    amount: float
    counterparty: str
    typology: str
    status: str
