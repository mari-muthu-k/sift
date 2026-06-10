
from db import get_db

def state_ref():
    return get_db().collection("healing_state").document("consolidation")