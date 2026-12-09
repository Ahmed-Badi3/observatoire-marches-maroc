"""Step 3.5: answer a question from the reports, and name document and page.

    python rag.py "Quel est le résultat net part du groupe de Maroc Telecom en 2024 ?"

1. find the companies and years named in the question (to filter the search);
2. retrieve the best chunks (meaning + words, filtered);
3. give them to the model, which answers only from them and cites [S1], [S2]...;
4. check that every number in the answer is really in the extracts.
This tool is an analysis aid, not investment advice.
"""

import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

import build_index
import embed
from chunk import COMPANY_NAMES
from eval_retrieval import Bm25, fuse
from extract import MODEL, MODULE_DIR, chat_with_retry

PROCESSED_DIR = MODULE_DIR / "data" / "processed"
TOTAL_CHUNKS = 10   # how many extracts are given to the model
DEPTH = 50

COMPANY_PATTERNS = {
    "attijariwafa": r"attijari",
    "maroc_telecom": r"maroc t[ée]l[ée]com|itissalat|(?<!\w)iam(?!\w)",
    "labelvie": r"label['’ ]?vie",
}
YEARS = [2023, 2024, 2025]
CITATION = r"[\[【]\s*S(\d+)\s*[\]】]"  # [S1], [ S1 ] or the full-width form

PROMPT = """You answer questions about the annual financial reports of Moroccan listed companies.
Use ONLY the extracts below. Each extract is labelled [S1], [S2]... with company, year and page.

Rules:
- Answer in French, briefly.
- After each figure or statement, cite its extract in brackets, for example [S2].
- Give figures as printed, with their unit (thousands or millions of dirhams, as written).
- Never compute, estimate or convert a figure. If a ratio is asked, give the printed
  components with their sources and say that the ratio itself is not stated.
- If the extracts do not contain the answer, answer exactly:
  "Je ne sais pas : les extraits retrouvés ne contiennent pas cette information."
- You do not give investment advice. If asked whether to buy, sell or invest, decline politely
  and say that you only describe what the reports say.
- Say whether a figure is the group share or the total when the extract shows it.

EXTRACTS:
{extracts}

QUESTION: {question}"""


def detect(question):
    """Companies and years named in the question (empty list = not named)."""
    text = question.lower().replace("’", "'")
    companies = [slug for slug, pattern in COMPANY_PATTERNS.items()
                 if re.search(pattern, text)]
    years = [y for y in YEARS if str(y) in text]
    if re.search(r"3 ans|trois ans|trois exercices|sur la période", text):
        years = years or YEARS
    return companies, years


class Assistant:
    def __init__(self):
        load_dotenv(MODULE_DIR / ".env")
        self.chunks = pd.read_csv(PROCESSED_DIR / "chunks.csv")
        self.by_id = self.chunks.set_index("chunk_id").to_dict("index")
        self.ids = self.chunks.chunk_id.to_numpy()
        self.bm25 = Bm25(self.chunks.text.tolist())
        self.collection = build_index.open_collection()
        self.embed_client = embed.make_client()
        self.chat_client = InferenceClient(api_key=os.environ["HF_TOKEN"])

    def search(self, question, company=None, year=None, n=TOTAL_CHUNKS, vector=None):
        """The n best chunk ids inside one company and/or year (meaning + words, merged)."""
        if vector is None:
            vector = embed.embed_one(self.embed_client, question, "query").tolist()
        conditions = []
        if company:
            conditions.append({"company": company})
        if year:
            conditions.append({"year": year})
        where = {"$and": conditions} if len(conditions) > 1 else (conditions[0] if conditions else None)
        semantic = self.collection.query(query_embeddings=[vector], n_results=DEPTH,
                                         where=where)["ids"][0]
        mask = np.ones(len(self.chunks), dtype=bool)
        if company:
            mask &= (self.chunks.company == company).to_numpy()
        if year:
            mask &= (self.chunks.year == year).to_numpy()
        keyword_scores = np.where(mask, self.bm25.scores(question), -1)
        keyword = [self.ids[j] for j in np.argsort(-keyword_scores)[:DEPTH]]
        return fuse(semantic, keyword)[:n]

    def retrieve(self, question):
        """Best chunks, searched inside each (company, year) named in the question."""
        companies, years = detect(question)
        scopes = [(c, y) for c in companies for y in years] if companies and years else \
                 [(c, None) for c in companies] if companies else [(None, None)]
        per_scope = max(2, TOTAL_CHUNKS // len(scopes))
        vector = embed.embed_one(self.embed_client, question, "query").tolist()
        chosen = []
        for company, year in scopes:
            chosen += self.search(question, company, year, per_scope, vector)
        return chosen[:TOTAL_CHUNKS + 2], (companies, years)

    def answer(self, question):
        chunk_ids, scope = self.retrieve(question)
        extracts = []
        for number, chunk_id in enumerate(chunk_ids, start=1):
            chunk = self.by_id[chunk_id]
            header = (f"[S{number}] {COMPANY_NAMES[chunk['company']]}, exercice {chunk['year']}, "
                      f"{chunk['source_file']}, page {chunk['page']}")
            extracts.append(f"{header}\n{chunk['text']}")
        response = chat_with_retry(
            self.chat_client,
            model=MODEL,
            messages=[{"role": "user", "content": PROMPT.format(
                extracts="\n\n".join(extracts), question=question)}],
            temperature=0,
            max_tokens=3000,
        )
        text = response.choices[0].message.content.strip()
        return text, chunk_ids, scope


def digits(text):
    return re.sub(r"\D", "", text)


def check_answer(text, chunk_ids, by_id):
    """Cited sources, and numbers of the answer that no extract contains."""
    cited = sorted({int(n) for n in re.findall(CITATION, text) if 0 < int(n) <= len(chunk_ids)})
    haystack = digits(" ".join(by_id[c]["text"] for c in chunk_ids))
    body = re.sub(CITATION, "", text)
    unknown = []
    for number in re.findall(r"\d[\d  .,]*\d|\d", body):
        if len(digits(number)) >= 3 and digits(number) not in haystack and int(digits(number)) not in (2023, 2024, 2025):
            unknown.append(number.strip())
    return cited, unknown


def main():
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        raise SystemExit('Usage: python rag.py "your question"')
    assistant = Assistant()
    text, chunk_ids, (companies, years) = assistant.answer(question)
    cited, unknown = check_answer(text, chunk_ids, assistant.by_id)

    print(f"Question : {question}")
    print(f"Recherche : sociétés {companies or 'non précisées'}, années {years or 'non précisées'}\n")
    print(text, "\n")
    if cited:
        print("Sources citées :")
        for n in cited:
            c = assistant.by_id[chunk_ids[n - 1]]
            print(f"  [S{n}] {COMPANY_NAMES[c['company']]} {c['year']} — {c['source_file']}, page {c['page']}")
    if unknown:
        print(f"\nATTENTION : chiffres de la réponse absents des extraits : {unknown}")
    print("\nOutil d'analyse : ce n'est pas un conseil en investissement.")


if __name__ == "__main__":
    main()
