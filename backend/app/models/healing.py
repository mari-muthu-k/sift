from pydantic import BaseModel

class ApproveBody(BaseModel):
    typology: str
    proposal_id: str

class RejectBody(BaseModel):
    typology: str
    proposal_id: str