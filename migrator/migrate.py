import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from db import get_db
from models import Alert, Decision, Disposition, DriftSignal, FixProposal

HERE = Path(__file__).parent


def seed(col, docs):
    created = skipped = 0
    for doc_id, data in docs:
        ref = col.document(doc_id)
        if ref.get().exists:
            skipped += 1
        else:
            ref.set(data)
            created += 1
    return created, skipped


def main():
    try:
        db = get_db()
        db.collection("_health").document("ping").get()
    except Exception as e:
        print(f"couldn't connect to Firestore: {e}")
        sys.exit(1)

    raw = json.loads((HERE / "mock_data.json").read_text())

    alerts      = [Alert.model_validate(a)       for a in raw["alerts"]]

    runs = [
        ("alerts",        [(a.id,       a.model_dump()) for a in alerts]),
    ]

    for name, docs in runs:
        created, skipped = seed(db.collection(name), docs)
        print(f"{name}: {created} created, {skipped} skipped")


if __name__ == "__main__":
    main()
