"""Step 2, part B: ask the model for the dividend per share.

One call per report, on the page where the dividend is mentioned (see dividends.csv).
When a report only gives the total amount, the right answer is null.
The reference values are NOT sent to the model.

Output: eval/step2_dividend.csv
"""

import json
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

from extract import MODEL, MODULE_DIR, PROCESSED_DIR, RUNS, chat_with_retry, read_page

PROMPT = """You read one page of a French annual financial report.
Extract the dividend per share (dividende par action) proposed for the financial year {year}.
Rules:
- Copy the number exactly as printed on the page, digits and separators only.
  Put no unit and no other text in the number field.
- Put the unit in the "unit" field, as written on the page.
- Only a dividend PER SHARE counts. If the page gives only a total amount of dividends
  (for example in millions of dirhams), answer null. Never compute it yourself.
- If the value is not on the page, answer null. Never guess.

PAGE TEXT:
{page_text}"""

SCHEMA = {
    "type": "object",
    "properties": {
        "dividend_per_share": {"type": ["string", "null"]},
        "unit": {"type": ["string", "null"]},
    },
    "required": ["dividend_per_share", "unit"],
    "additionalProperties": False,
}


def ask_model(client, year, page_text):
    response = chat_with_retry(
        client,
        model=MODEL,
        messages=[{"role": "user", "content": PROMPT.format(year=year, page_text=page_text)}],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "dividend", "schema": SCHEMA, "strict": True},
        },
        temperature=0,
        max_tokens=2000,
    )
    return json.loads(response.choices[0].message.content), response.usage


def to_number(text):
    """'4,00' -> 4.0 ; None or unreadable text -> None."""
    if text is None or pd.isna(text):
        return None
    try:
        return float(str(text).replace(" ", "").replace(" ", "").replace(",", "."))
    except ValueError:
        return None


def same_value(expected, answer):
    """Two missing values are equal (null expected, null answered)."""
    expected, answer = to_number(expected), to_number(answer)
    if expected is None or answer is None:
        return expected is None and answer is None
    return abs(expected - answer) < 1e-9


def main():
    load_dotenv(MODULE_DIR / ".env")
    client = InferenceClient(api_key=os.environ["HF_TOKEN"])
    reference = pd.read_csv(PROCESSED_DIR / "dividends.csv")

    rows, sent, received = [], 0, 0
    for run in range(1, RUNS + 1):
        for item in reference.itertuples():
            try:
                answer, usage = ask_model(client, item.year, read_page(item.source_file, item.page))
                sent += usage.prompt_tokens
                received += usage.completion_tokens
                error = ""
            except Exception as problem:
                answer = {"dividend_per_share": None, "unit": None}
                error = f"{type(problem).__name__}: {problem}"[:200]
            rows.append({
                "run": run,
                "company": item.company,
                "year": item.year,
                "source_file": item.source_file,
                "page": item.page,
                "expected": item.dividend_per_share_mad,
                "model_answer": answer["dividend_per_share"],
                "model_unit": answer["unit"],
                "match": same_value(item.dividend_per_share_mad, answer["dividend_per_share"]),
                "error": error,
            })
        print(f"done: run {run}", flush=True)

    table = pd.DataFrame(rows)
    (MODULE_DIR / "eval").mkdir(exist_ok=True)
    table.to_csv(MODULE_DIR / "eval" / "step2_dividend.csv", index=False)

    print(table.groupby("run").match.agg(["sum", "size"]).to_string())
    print(table[~table.match][["run", "company", "year", "expected", "model_answer", "error"]]
          .to_string(index=False))
    print(f"tokens sent: {sent}, received: {received}")


if __name__ == "__main__":
    main()
