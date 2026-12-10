"""Step 5.2: score table from eval/step5_runs.csv. Re-scores the stored answers (no model call).

    python summary_step5.py
"""

import pandas as pd

import eval_agent as ev

runs = pd.read_csv(ev.RUNS_FILE, dtype=str).fillna("")
questions = pd.read_csv(ev.QUESTIONS, dtype=str).fillna("").set_index("id", drop=False)

rows = []
for _, r in runs.iterrows():
    calls = [{"tool": t} for t in r["tools"].split(",") if t]
    answer = r["answer"].replace(" ⏎ ", "\n")
    ok, src, tool = ev.score(questions.loc[r["id"]], answer, calls)
    rows.append({"version": r["version"], "id": r["id"], "category": r["category"], "run": r["run"],
                 "answer_ok": ok, "source_ok": src, "tool_ok": tool})
d = pd.DataFrame(rows)

for version, part in d.groupby("version"):
    print(f"\n=== version {version} : {len(part)} essais ===")
    for name, column in [("réponse", "answer_ok"), ("source", "source_ok"), ("outil", "tool_ok")]:
        scored = part[part[column] != ""]
        print(f"{name:8s}: {int((scored[column] == True).sum())} / {len(scored)}")
    print("\npar catégorie (réponses justes / essais notés) :")
    scored = part[part["answer_ok"] != ""]
    print(scored.groupby("category")["answer_ok"].agg(lambda s: f"{int((s == True).sum())}/{len(s)}").to_string())
    per_question = part[part["answer_ok"] != ""].groupby("id")["answer_ok"].agg(lambda s: int((s == True).sum()))
    print("\nquestions avec au moins un essai faux :", {k: f"{v}/3" for k, v in per_question.items() if v < 3})
