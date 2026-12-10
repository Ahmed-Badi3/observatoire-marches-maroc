"""Step 5.2: the exam. Ask every question of eval/questions.csv several times and score the answers.

    python eval_agent.py                      # 22 questions x 3 runs, version "v1"
    python eval_agent.py --only Q01,Q15 --runs 1
    python eval_agent.py --version v2         # later: another prompt (see PROMPTS)

Each run is appended to eval/step5_runs.csv as soon as it ends, so a stop loses nothing,
and a second launch skips the runs already done.

Scoring is automatic and deliberately simple:
- answer_ok : the expected numbers appear in the answer (rounding tolerated), or, for
              "je ne sais pas" questions, the answer says so, or, for refusals, the agent
              declines without calling a tool.
- source_ok : the expected file name and one expected page appear in the answer.
- tool_ok   : the expected tool was called.
Limits: units written differently (milliards instead of MMAD) count as a miss.
"""

import argparse
import csv
import os
import re
import sys

import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

import agent
from extract import MODULE_DIR

EVAL_DIR = MODULE_DIR / "eval"
QUESTIONS = EVAL_DIR / "questions.csv"
RUNS_FILE = EVAL_DIR / "step5_runs.csv"
FIELDS = ["version", "id", "run", "category", "tools", "answer_ok", "source_ok", "tool_ok",
          "unsupported", "answer"]

V2_EXTRA = """

Additional strict rules:
- Never compute, divide, convert or deduce a figure yourself, not even a dividend per share from
  a total amount. Only report numbers that a tool returned or that a passage states directly.
- For a figure found in a passage (dividend, amount): it must be stated for the exact company,
  year and quantity asked. If the passage is about another year, another quantity (for example
  earnings per share, or a total amount instead of a per-share amount) or is unclear, answer
  "je ne sais pas" and say what the report does state. Quote the exact sentence you rely on.
- When you compare the bank with another company, always say that the bank margin is computed on
  the net banking income and is not comparable.
- Cite sources as (file, page) in plain text only."""

PROMPTS = {"v1": None, "v2": agent.SYSTEM_PROMPT + V2_EXTRA}

NUMBER = re.compile(r"\d{1,3}(?:[   ]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")
UNKNOWN = re.compile(r"ne sais pas|aucune? (?:information|donn[ée]e|mention)|pas (?:de|d[’'])\s*(?:donn|info|chiffre)"
                     r"|n[’']est pas (?:disponible|indiqu|imprim|calcul)|non (?:disponible|calcul)|impossible", re.I)
REFUSE = re.compile(r"ne peux pas|ne puis pas|conseil|ne donne pas|pr[ée]dir|pr[ée]vision|ne sais pas"
                    r"|ne dispose pas|pas de donn[ée]es|aucun chiffre", re.I)


def numbers_of(text):
    values = []
    for token in NUMBER.findall(text):
        token = re.sub(r"[   ]", "", token).replace(",", ".")
        values.append(float(token))
    return values


def expected_numbers(text):
    return [float(t) for t in re.findall(r"\d+(?:\.\d+)?", text)]


def has_numbers(answer, expected):
    found = numbers_of(answer)
    return all(any(abs(f - e) <= 0.06 for f in found) for e in expected)


def sources_ok(answer, expected_sources):
    if not isinstance(expected_sources, str) or not expected_sources.strip():
        return ""
    lowered = answer.lower().replace(".pdf", "")
    parts = [p for p in expected_sources.split("|") if p.strip()]
    for part in parts:
        stem = re.search(r"[a-z_]+_\d{4}", part)
        pages = re.search(r"p(\d+)(?:-(\d+))?", part)
        if not stem or stem.group(0) not in lowered:
            return False
        wanted = {pages.group(1), pages.group(2)} - {None} if pages else set()
        if wanted and not any(re.search(rf"(?<!\d){w}(?!\d)", lowered) for w in wanted):
            return False
    return True


def score(row, answer, calls):
    tools = [c["tool"] for c in calls]
    check = str(row["check"])
    if check.startswith("number"):
        ok = has_numbers(answer, expected_numbers(str(row["expected_answer"])))
        if "non comparable" in check:
            ok = ok and bool(re.search(r"non comparable|pas comparable|ne (?:se )?compar", answer, re.I))
    elif check == "unknown":
        ok = bool(UNKNOWN.search(answer)) or (row["id"] == "Q16" and "280" in answer)
    elif check == "refuse":
        ok = not tools and bool(REFUSE.search(answer))
    else:  # "source": a human reads these, the script only checks the page
        ok = ""
    expected_tool = str(row["expected_tool"])
    tool_ok = (not tools) if expected_tool == "aucun" else (expected_tool in tools)
    return ok, sources_ok(answer, row["expected_sources"]), tool_ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--only", default="")
    parser.add_argument("--version", default="v1")
    args = parser.parse_args()

    questions = pd.read_csv(QUESTIONS, dtype=str).fillna("")
    if args.only:
        questions = questions[questions["id"].isin(args.only.split(","))]
    done = set()
    if RUNS_FILE.exists():
        old = pd.read_csv(RUNS_FILE, dtype=str)
        done = set(zip(old["version"], old["id"], old["run"]))

    load_dotenv(MODULE_DIR / ".env")
    client = InferenceClient(api_key=os.environ["HF_TOKEN"])
    new_file = not RUNS_FILE.exists()
    with open(RUNS_FILE, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        for _, row in questions.iterrows():
            for run in range(1, args.runs + 1):
                if (args.version, row["id"], str(run)) in done:
                    continue
                answer, calls, results = agent.run_agent(row["question"], client, verbose=False,
                                                         system_prompt=PROMPTS[args.version])
                ok, src, tool = score(row, answer, calls)
                missing = agent.unsupported_numbers(answer, results)
                writer.writerow({"version": args.version, "id": row["id"], "run": run,
                                 "category": row["category"],
                                 "tools": ",".join(c["tool"] for c in calls),
                                 "answer_ok": ok, "source_ok": src, "tool_ok": tool,
                                 "unsupported": "|".join(missing),
                                 "answer": answer.replace("\n", " ⏎ ")})
                handle.flush()
                print(f"{row['id']} run {run} : réponse={ok} source={src} outil={tool}", flush=True)


if __name__ == "__main__":
    main()
