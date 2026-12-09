"""Step 3.4: measure how well the search finds the right page.

18 questions (revenue and net income, 3 companies, 3 years). The right page of each is
known from data/processed/figures.csv. For each search method we look at the rank of
the first good result.

Two ways to be "good":
  page   : a result comes from the exact page cited in figures.csv;
  answer : a result contains the printed number, in the right report.

Methods:
  semantic : search by meaning (Chroma);
  keyword  : search by words (BM25, written here, no new library);
  hybrid   : both rankings merged (reciprocal rank fusion);
  + filter : only the chunks of the right company and year are searched.

Output: eval/retrieval_baseline.csv
"""

import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

import build_index
import embed
import variant
from chunk import COMPANY_NAMES

MODULE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = MODULE_DIR / "data" / "processed"
DEPTH = 100  # how many results each ranking keeps


def tokens(text):
    return re.findall(r"\w+", text.lower())


class Bm25:
    """Keyword scoring: a word that is rare in the reports counts more."""

    def __init__(self, documents, k1=1.5, b=0.75):
        self.counts = [Counter(tokens(d)) for d in documents]
        self.lengths = np.array([sum(c.values()) for c in self.counts], dtype=float)
        self.avg_length = self.lengths.mean()
        document_frequency = Counter(word for c in self.counts for word in c)
        n = len(documents)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in document_frequency.items()}
        self.k1, self.b = k1, b

    def scores(self, query):
        result = np.zeros(len(self.counts))
        for word in set(tokens(query)):
            if word not in self.idf:
                continue
            for i, count in enumerate(self.counts):
                frequency = count.get(word, 0)
                if frequency:
                    norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avg_length)
                    result[i] += self.idf[word] * frequency * (self.k1 + 1) / (frequency + norm)
        return result


def question_for(row):
    name = COMPANY_NAMES[row.company]
    if row.metric == "revenue" and row.company == "attijariwafa":
        return f"Quel est le produit net bancaire de {name} en {row.year} ?"
    if row.metric == "revenue":
        return f"Quel est le chiffre d'affaires de {name} en {row.year} ?"
    return f"Quel est le résultat net part du groupe de {name} en {row.year} ?"


def first_rank(ranked_ids, chunks_by_id, row, kind):
    """Rank (1 = best) of the first good result, or None if there is none in the list."""
    for rank, chunk_id in enumerate(ranked_ids, start=1):
        chunk = chunks_by_id[chunk_id]
        if chunk["source_file"] != row.source_file:
            continue
        if kind == "page" and chunk["page"] == row.page:
            return rank
        if kind == "answer" and row.printed_value in chunk["text"]:
            return rank
    return None


def fuse(ranking_a, ranking_b, k=60):
    """Reciprocal rank fusion: a result near the top of either list goes up."""
    scores = Counter()
    for ranking in (ranking_a, ranking_b):
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] += 1 / (k + rank)
    return [chunk_id for chunk_id, _ in scores.most_common()]


def main():
    suffix = variant.suffix()
    chunks = pd.read_csv(PROCESSED_DIR / f"chunks{suffix}.csv")
    chunks_by_id = chunks.set_index("chunk_id").to_dict("index")
    ids = chunks.chunk_id.to_numpy()
    bm25 = Bm25(chunks.text.tolist())
    collection = build_index.open_collection(suffix)
    client = embed.make_client()

    figures = pd.read_csv(PROCESSED_DIR / "figures.csv", dtype={"printed_value": str})
    targets = figures[figures.metric.isin(["revenue", "net_income"]) & (figures.year >= 2023)]
    targets = targets.reset_index(drop=True)
    questions = [question_for(row) for row in targets.itertuples()]
    query_vectors = embed.embed_batch(client, questions, "query")

    results = []
    for i, row in enumerate(targets.itertuples()):
        in_scope = ((chunks.company == row.company) & (chunks.year == row.year)).to_numpy()
        for use_filter in (False, True):
            where = ({"$and": [{"company": row.company}, {"year": int(row.year)}]}
                     if use_filter else None)
            semantic = collection.query(query_embeddings=[query_vectors[i].tolist()],
                                        n_results=DEPTH, where=where)["ids"][0]
            keyword_scores = bm25.scores(questions[i])
            if use_filter:
                keyword_scores = np.where(in_scope, keyword_scores, -1)
            keyword = [ids[j] for j in np.argsort(-keyword_scores)[:DEPTH]]
            for method, ranked in (("semantic", semantic), ("keyword", keyword),
                                   ("hybrid", fuse(semantic, keyword))):
                results.append({
                    "question": questions[i], "company": row.company, "year": row.year,
                    "metric": row.metric, "method": method, "filter": use_filter,
                    "rank_page": first_rank(ranked, chunks_by_id, row, "page"),
                    "rank_answer": first_rank(ranked, chunks_by_id, row, "answer"),
                })

    table = pd.DataFrame(results)
    (MODULE_DIR / "eval").mkdir(exist_ok=True)
    table.to_csv(MODULE_DIR / "eval" / f"retrieval{suffix or '_baseline'}.csv", index=False)

    summary = []
    for (method, use_filter), group in table.groupby(["method", "filter"]):
        line = {"method": method, "filter": "yes" if use_filter else "no"}
        for kind in ("page", "answer"):
            ranks = group[f"rank_{kind}"]
            for k in (1, 5, 10, 20):
                line[f"{kind}@{k}"] = int((ranks <= k).sum())
        summary.append(line)
    print(f"{len(questions)} questions; number of questions whose good result is in the top k:")
    print(pd.DataFrame(summary).to_string(index=False))


if __name__ == "__main__":
    main()
