from db import get_db
from models.lesson import Lesson
import uuid


def get(typology:str):
     get_db().collection("lesson_proposals").document(typology).get()

def upsert(curr_lesson: Lesson) -> None:
    get_db().collection("lesson_proposals").document(uuid.uuid4()).set(curr_lesson.model_dump())

