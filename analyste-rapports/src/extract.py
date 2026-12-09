"""Step 2: ask a language model to extract figures from one page, then check them.

One call per income statement: 3 companies x 3 years.
The reference values come from data/processed/figures.csv and are NOT sent to the model.

Output: eval/step2_results.csv
"""

import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

MODULE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = MODULE_DIR / "data" / "processed"

MODEL = "openai/gpt-oss-120b"
# What "revenue" means depends on the company.
REVENUE_LABEL = {
    "attijariwafa": 'the "produit net bancaire" (the company is a bank)',
    "maroc_telecom": "the consolidated \"chiffre d'affaires\"",
    "labelvie": "the consolidated \"chiffre d'affaires\"",
}

PROMPT = """You read one page of a French annual financial report.
Extract, for the financial year {year} only (not the previous year):
- revenue: {revenue_label};
- net_income: the net income, group share ("résultat net part du groupe").
Copy each number exactly as printed on the page. Give the unit as written on the page.
If a value is not on the page, answer null. Never guess or compute.

PAGE TEXT:
{page_text}"""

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


def ask_model(client, company, year, page_text):
    """Send one page to the model, return its answer and the token usage."""
    prompt = PROMPT.format(year=year, revenue_label=REVENUE_LABEL[company], page_text=page_text)
    response = client.chat_completion(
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


def main():
    load_dotenv(MODULE_DIR / ".env")
    client = InferenceClient(api_key=os.environ["HF_TOKEN"])

    figures = pd.read_csv(PROCESSED_DIR / "figures.csv", dtype={"printed_value": str})
    targets = figures[figures.metric.isin(["revenue", "net_income"]) & (figures.year >= 2023)]

    rows, sent, received = [], 0, 0
    for (company, year, source_file, page), reference in targets.groupby(
            ["company", "year", "source_file", "page"]):
        try:
            answer, usage = ask_model(client, company, year, read_page(source_file, page))
            sent += usage.prompt_tokens
            received += usage.completion_tokens
            error = ""
        except Exception as problem:  # keep going, and record what failed
            answer = {"revenue": None, "net_income": None, "unit": None}
            error = f"{type(problem).__name__}: {problem}"[:200]
        for item in reference.itertuples():
            rows.append({
                "company": company,
                "year": year,
                "source_file": source_file,
                "page": page,
                "metric": item.metric,
                "expected": item.printed_value,
                "model_answer": answer[item.metric],
                "model_unit": answer["unit"],
                "match": digits(answer[item.metric]) == digits(item.printed_value),
                "error": error,
            })
        print(f"done: {source_file} p.{page}")

    table = pd.DataFrame(rows)
    eval_dir = MODULE_DIR / "eval"
    eval_dir.mkdir(exist_ok=True)
    table.to_csv(eval_dir / "step2_results.csv", index=False)

    columns = ["company", "year", "metric", "expected", "model_answer", "model_unit", "match"]
    print(table[columns].to_string(index=False))
    for message in table.error[table.error != ""].unique():
        print("error:", message)
    print(f"correct: {table.match.sum()} / {len(table)}")
    print(f"tokens sent: {sent}, received: {received}")


if __name__ == "__main__":
    main()
