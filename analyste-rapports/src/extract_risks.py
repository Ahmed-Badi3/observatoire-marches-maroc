"""Step 2, part C: ask the model for up to 3 risks, each with a verbatim quote.

Two kinds of pages:
  - "risk"  : the page describes risk factors, the model should list some;
  - "trap"  : a financial statement, the model should return an empty list.

Automatic check: is each quote really on the page?
  exact = the quote appears word for word (spaces ignored);
  fuzzy = at least 85 % of its words appear on the page (two-column pages mix lines).
Whether a risk is well chosen is judged by a human, from eval/step2_risks.csv.

Output: eval/step2_risks.csv
"""

import json
import os
import re

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

from extract import MODEL, MODULE_DIR, RUNS, chat_with_retry, read_page

PAGES = [
    ("attijariwafa_2025.pdf", 33, "risk"),
    ("maroc_telecom_2023.pdf", 23, "risk"),
    ("maroc_telecom_2023.pdf", 24, "risk"),
    ("attijariwafa_2025.pdf", 96, "trap"),
    ("maroc_telecom_2024.pdf", 25, "trap"),
    ("labelvie_2025.pdf", 54, "trap"),
]

PROMPT = """You read one page of a French annual financial report.
List up to 3 main risks that the page describes for the company.
For each risk give:
- "title": a short title in French;
- "quote": a short passage (at most 25 words) copied EXACTLY from the page, as proof.
If the page does not describe risks to the company (for example a table of accounts),
return an empty list. Never invent a risk and never write a quote that is not on the page.

PAGE TEXT:
{page_text}"""

SCHEMA = {
    "type": "object",
    "properties": {
        "risks": {
            "type": "array",
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {"title": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["title", "quote"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["risks"],
    "additionalProperties": False,
}


def ask_model(client, page_text):
    response = chat_with_retry(
        client,
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT.format(page_text=page_text)}],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "risks", "schema": SCHEMA, "strict": True},
        },
        temperature=0,
        max_tokens=3000,
    )
    return json.loads(response.choices[0].message.content)["risks"], response.usage


def normalise(text):
    """Lower case, no accents-sensitive tricks, quotes unified, spaces collapsed."""
    text = text.replace("’", "'").replace(" ", " ").lower()
    return " ".join(re.sub(r"[^\w' ]", " ", text).split())


def check_quote(quote, page_text):
    page, words = normalise(page_text), normalise(quote).split()
    exact = normalise(quote) in page
    page_words = set(page.split())
    share = sum(word in page_words for word in words) / len(words) if words else 0
    return exact, share >= 0.85


def main():
    load_dotenv(MODULE_DIR / ".env")
    client = InferenceClient(api_key=os.environ["HF_TOKEN"])

    rows, sent, received = [], 0, 0
    for run in range(1, RUNS + 1):
        for source_file, page, kind in PAGES:
            text = read_page(source_file, page)
            try:
                risks, usage = ask_model(client, text)
                sent += usage.prompt_tokens
                received += usage.completion_tokens
                error = ""
            except Exception as problem:
                risks, error = [], f"{type(problem).__name__}: {problem}"[:200]
            base = {"run": run, "source_file": source_file, "page": page, "kind": kind, "error": error}
            if not risks:
                rows.append({**base, "n_risks": 0, "title": "", "quote": "", "exact": None, "fuzzy": None})
            for risk in risks:
                exact, fuzzy = check_quote(risk["quote"], text)
                rows.append({**base, "n_risks": len(risks), "title": risk["title"],
                             "quote": risk["quote"], "exact": exact, "fuzzy": fuzzy})
        print(f"done: run {run}", flush=True)

    table = pd.DataFrame(rows)
    (MODULE_DIR / "eval").mkdir(exist_ok=True)
    table.to_csv(MODULE_DIR / "eval" / "step2_risks.csv", index=False)

    quoted = table[table.n_risks > 0]
    print("quotes found word for word:", int(quoted.exact.sum()), "/", len(quoted))
    print("quotes found (fuzzy)      :", int(quoted.fuzzy.sum()), "/", len(quoted))
    calls = table.drop_duplicates(["run", "source_file", "page"])
    for kind, group in calls.groupby("kind"):
        print(f"{kind}: calls with at least one risk = {int((group.n_risks > 0).sum())} / {len(group)}")
    print(f"tokens sent: {sent}, received: {received}")


if __name__ == "__main__":
    main()
