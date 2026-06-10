from numpy import float64
from pydantic import BaseModel
from datetime import datetime
from typing import Literal

class Lesson(BaseModel):
    id: str 
    version : float64
    lesson: dict 
    applied_ts : datetime
    supporting_alert_ids : list[str]
    status : Literal["approved", "rejected"]
    
class LessonResult(BaseModel):
    lesson: str | None = None
    supporting_alert_ids: list[str] = []
    confidence: str = "low"