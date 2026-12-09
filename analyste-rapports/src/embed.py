"""Step 3.2: turn texts into vectors (numbers that represent their meaning).

The model "multilingual-e5-large" expects a prefix:
  "passage: " before a text that will be searched, "query: " before a question.
"""

import os
import time

import numpy as np
from dotenv import load_dotenv
from huggingface_hub import InferenceClient
from huggingface_hub.errors import HfHubHTTPError

from extract import MODULE_DIR

EMBED_MODEL = "intfloat/multilingual-e5-large"
EMBED_PROVIDER = "deepinfra"  # fixed, so that all vectors come from the same place


def make_client():
    load_dotenv(MODULE_DIR / ".env")
    return InferenceClient(provider=EMBED_PROVIDER, api_key=os.environ["HF_TOKEN"])


def embed_one(client, text, kind, attempts=5):
    """Vector of one text. kind is "passage" or "query". Waits and retries on 429."""
    for attempt in range(1, attempts + 1):
        try:
            result = client.feature_extraction(f"{kind}: {text}", model=EMBED_MODEL)
            return np.asarray(result, dtype=np.float32).reshape(-1)
        except HfHubHTTPError as problem:
            status = getattr(problem.response, "status_code", None)
            if status != 429 or attempt == attempts:
                raise
            print(f"  429 too many requests, waiting {15 * attempt} s", flush=True)
            time.sleep(15 * attempt)


def embed_batch(client, texts, kind, attempts=5):
    """Vectors of several texts in one call, one row per text. Waits and retries on 429."""
    prefixed = [f"{kind}: {text}" for text in texts]
    for attempt in range(1, attempts + 1):
        try:
            result = client.feature_extraction(prefixed, model=EMBED_MODEL)
            return np.asarray(result, dtype=np.float32).reshape(len(texts), -1)
        except HfHubHTTPError as problem:
            status = getattr(problem.response, "status_code", None)
            if status != 429 or attempt == attempts:
                raise
            print(f"  429 too many requests, waiting {15 * attempt} s", flush=True)
            time.sleep(15 * attempt)


def cosine(vector, matrix):
    """Similarity between one vector and each row of a matrix (1 = same meaning)."""
    vector = vector / np.linalg.norm(vector)
    matrix = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix @ vector
