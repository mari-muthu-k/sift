import os
import functools
from google.cloud import firestore


@functools.cache
def get_db() -> firestore.Client:
    return firestore.Client(project=os.environ["GOOGLE_CLOUD_PROJECT"])
