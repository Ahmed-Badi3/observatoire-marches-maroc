"""Step 3.2: turn all the chunks into vectors, 16 texts per call.

Input : data/processed/chunks.csv
Output: data/processed/embeddings.npy  (one row per chunk, same order as chunks.csv)

A partial file is saved every 20 batches: if the run stops, running it again resumes.
"""

import time
from pathlib import Path

import numpy as np
import pandas as pd

import embed
import variant

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
BATCH_SIZE = 16
SAVE_EVERY = 20  # batches


def main():
    suffix = variant.suffix()
    chunks = pd.read_csv(PROCESSED_DIR / f"chunks{suffix}.csv")
    texts = chunks.embed_text.tolist()
    partial_file = PROCESSED_DIR / f"embeddings_partial{suffix}.npy"

    done = np.load(partial_file) if partial_file.exists() else np.zeros((0, 1024), dtype=np.float32)
    print(f"{len(texts)} chunks, already done: {len(done)}", flush=True)

    client = embed.make_client()
    blocks, start = [done], time.time()
    for batch_number, first in enumerate(range(len(done), len(texts), BATCH_SIZE), start=1):
        blocks.append(embed.embed_batch(client, texts[first:first + BATCH_SIZE], "passage"))
        if batch_number % SAVE_EVERY == 0:
            np.save(partial_file, np.vstack(blocks))
            print(f"  {min(first + BATCH_SIZE, len(texts))} / {len(texts)} "
                  f"({time.time() - start:.0f} s)", flush=True)

    vectors = np.vstack(blocks)
    assert vectors.shape == (len(texts), 1024), vectors.shape
    np.save(PROCESSED_DIR / f"embeddings{suffix}.npy", vectors)
    partial_file.unlink(missing_ok=True)
    print(f"done: {vectors.shape} in {time.time() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main()
