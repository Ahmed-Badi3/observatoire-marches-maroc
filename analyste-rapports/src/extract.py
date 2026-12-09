"""Step 2: ask a language model to extract figures from one page, then check them.

One call per income statement: 3 companies x 3 years.
The reference values come from data/processed/figures.csv and are NOT sent to the model.

Two prompt versions are compared, each run several times with the same provider:
  v1 = first prompt, v2 = v1 + a warning about note numbers + "number only".

Output: eval/step2_v1_v2.csv
"""

import json
import os
import re
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import InferenceClient
from huggingface_hub.errors import HfHubHTTPError

MODULE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = MODULE_DIR / "data" / "processed"

# The suffix after ":" fixes the provider, so that every run is comparable.
MODEL = "openai/gpt-oss-120b:near-ai"
RUNS = 3

# What "revenue" means depends on the company.
REVENUE_LABEL = {
    "attijariwafa": 'the "produit net bancaire" (the company is a bank)',
    "maroc_telecom": "the consolidated \"chiffre d'affaires\"",
    "labelvie": "the consolidated \"chiffre d'affaires\"",
}

PROMPT_V1 = """You read one page of a French annual financial report.
Extract, for the financial year {year} only (not the previous year):
- revenue: {revenue_label};
- net_income: the net income, group share ("résultat net part du groupe").
Copy each number exactly as printed on the page. Give the unit as written on the page.
If a value is not on the page, answer null. Never guess or compute.

PAGE TEXT:
{page_text}"""

PROMPT_V2 = """You read one page of a French annual financial report.
Extract, for the financial year {year} only (not the previous year):
- revenue: {revenue_label};
- net_income: the net income, group share ("résultat net part du groupe").
Rules:
- Copy each number exactly as printed on the page, digits and separators only.
  Put no unit and no other text in the number fields.
- Some tables have a "Note" column with small reference numbers (for example 17).
  A note number is never part of an amount.
- Put the unit in the "unit" field, as written on the page. If the page prints no
  unit, answer null for the unit.
- If a value is not on the page, answer null. Never guess or compute.

PAGE TEXT:
{page_text}"""

PROMPTS = {"v1": PROMPT_V1, "v2": PROMPT_V2}

# The shape the answer must follow.
SCHEMA = {
    "type": "object",
    "properties": {
        "revenue": {"type": ["string", "null"]},
        "net_income": {"type": ["string", "null"]},
        "unit": {"type": ["string", "null"]},
    },
    "required": ["revenue", "net_income", "unit"],
    "additionalProperties": False,
}


def read_page(source_file, page):
    pages = pd.read_csv(PROCESSED_DIR / "pages.csv")
    match = pages[(pages.source_file == source_file) & (pages.page == page)]
    return match.text.iloc[0]


def chat_with_retry(client, attempts=5, **kwargs):
    """Call the model. If the server says "too many requests" (429), wait and try again."""
    for attempt in range(1, attempts + 1):
        try:
            return client.chat_completion(**kwargs)
        except HfHubHTTPError as problem:
            status = getattr(problem.response, "status_code", None)
            if status != 429 or attempt == attempts:
                raise
            print(f"  429 too many requests, waiting {15 * attempt} s (attempt {attempt})", flush=True)
            time.sleep(15 * attempt)


def ask_model(client, version, company, year, page_text):
    """Send one page to the model, return its answer and the token usage."""
    prompt = PROMPTS[version].format(
        year=year, revenue_label=REVENUE_LABEL[company], page_text=page_text)
    response = chat_with_retry(
        client,
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "figures", "schema": SCHEMA, "strict": True},
        },
        temperature=0,  # as repeatable as possible
        max_tokens=2000,
    )
    return json.loads(response.choices[0].message.content), response.usage


def digits(text):
    """Keep only the digits, so that '34 921 384' and '34921384' are equal."""
    return "".join(character for character in str(text) if character.isdigit())


def is_clean(text):
    """True when the answer contains only digits and separators (no unit, no words)."""
    return text is not None and re.fullmatch(r"[\d .,  ]+", str(text)) is not None


def main():
    load_dotenv(MODULE_DIR / ".env")
    client = InferenceClient(api_key=os.environ["HF_TOKEN"])

    figures = pd.read_csv(PROCESSED_DIR / "figures.csv", dtype={"printed_value": str})
    targets = figures[figures.metric.isin(["revenue", "net_income"]) & (figures.year >= 2023)]
    groups = list(targets.groupby(["company", "year", "source_file", "page"]))

    rows, sent, received = [], 0, 0
    for version in PROMPTS:
        for run in range(1, RUNS + 1):
            for (company, year, source_file, page), reference in groups:
                try:
                    answer, usage = ask_model(
                        client, version, company, year, read_page(source_file, page))
                    sent += usage.prompt_tokens
                    received += usage.completion_tokens
                    error = ""
                except Exception as problem:  # keep going, and record what failed
                    answer = {"revenue": None, "net_income": None, "unit": None}
                    error = f"{type(problem).__name__}: {problem}"[:200]
                for item in reference.itertuples():
                    rows.append({
                        "version": version,
                        "run": run,
                        "company": company,
                        "year": year,
                        "source_file": source_file,
                        "page": page,
                        "metric": item.metric,
                        "expected": item.printed_value,
                        "model_answer": answer[item.metric],
                        "model_unit": answer["unit"],
                        "match": digits(answer[item.metric]) == digits(item.printed_value),
                        "clean": is_clean(answer[item.metric]),
                        "error": error,
                    })
            print(f"done: {version} run {run}", flush=True)

    table = pd.DataFrame(rows)
    eval_dir = MODULE_DIR / "eval"
    eval_dir.mkdir(exist_ok=True)
    table.to_csv(eval_dir / "step2_v1_v2.csv", index=False)

    summary = table.groupby(["version", "run"]).agg(
        correct=("match", "sum"), clean=("clean", "sum"), total=("match", "size"))
    print(summary.to_string())
    for message in table.error[table.error != ""].unique():
        print("error:", message)
    print(f"tokens sent: {sent}, received: {received}")


if __name__ == "__main__":
    main()
