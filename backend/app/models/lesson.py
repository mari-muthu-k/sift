from pydantic import BaseModel

class LessonResult(BaseModel):
    lesson: str | None = None
    supporting_alert_ids: list[str] = []
    confidence: str = "low"