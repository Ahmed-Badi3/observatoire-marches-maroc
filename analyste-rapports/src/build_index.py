"""Step 3.3: put the chunks and their vectors into a Chroma index.

Input : data/processed/chunks.csv and embeddings.npy (same row order)
Output: data/processed/chroma/  (the index, a folder, not published in Git)

Each entry keeps its text and its identity (company, year, page, file),
so that a search can be filtered and every answer can name its source.
"""

import shutil
from pathlib import Path

import chromadb
import numpy as np
import pandas as pd

import variant

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
COLLECTION = "reports"
BATCH_SIZE = 500


def index_dir(suffix=""):
    return PROCESSED_DIR / f"chroma{suffix}"


def open_collection(suffix=""):
    client = chromadb.PersistentClient(path=str(index_dir(suffix)))
    return client.get_collection(COLLECTION)


def main():
    suffix = variant.suffix()
    chunks = pd.read_csv(PROCESSED_DIR / f"chunks{suffix}.csv")
    vectors = np.load(PROCESSED_DIR / f"embeddings{suffix}.npy")
    assert len(chunks) == len(vectors), "chunks and vectors must have the same length"

    shutil.rmtree(index_dir(suffix), ignore_errors=True)  # always rebuild from scratch
    client = chromadb.PersistentClient(path=str(index_dir(suffix)))
    # "cosine": similarity of meaning, as in our tests
    collection = client.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})

    for first in range(0, len(chunks), BATCH_SIZE):
        part = chunks.iloc[first:first + BATCH_SIZE]
        collection.add(
            ids=part.chunk_id.tolist(),
            embeddings=vectors[first:first + BATCH_SIZE].tolist(),
            documents=part.text.tolist(),
            metadatas=[
                {"company": row.company, "year": int(row.year), "page": int(row.page),
                 "source_file": row.source_file}
                for row in part.itertuples()
            ],
        )
    print(f"index built: {collection.count()} entries in {index_dir(suffix).name}/")


if __name__ == "__main__":
    main()
