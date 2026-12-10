"""Step 4.3: the model chooses its tools.

    python agent.py "Compare la marge nette de Label'Vie et d'Attijariwafa bank sur 3 ans"

Loop: the model either answers, or asks for a tool. We run the tool, give it the result,
and the model continues, up to MAX_TURNS times. Every tool call is printed.
This tool is an analysis aid, not investment advice.
"""

import json
import os
import re
import sys

from dotenv import load_dotenv
from huggingface_hub import InferenceClient

import tools
from extract import MODEL, MODULE_DIR, chat_with_retry

MAX_TURNS = 8

SYSTEM_PROMPT = """You are an analyst assistant for the annual reports of three Moroccan listed
companies (Attijariwafa bank, Maroc Telecom, Label'Vie), years 2023 to 2025.
You answer in French, briefly, with tools.

Rules:
- Ratios (net margin, ROE, gearing): ALWAYS call get_ratio or compare. Never compute a ratio yourself.
- Verified figures (revenue, net income, equity, debt): call get_figure.
- Anything else (risks, dividends, explanations, events): call search_reports, with the company
  and the year when the question names them, then read the passages.
- After every figure or statement, give its source as (file, page), taken from the tool results.
- Give figures with their unit. Round ratios to one decimal. For the bank, the margin is
  computed on the net banking income: say that it is not comparable with the other two.
- If a tool returns an error or nothing useful, say that you do not know. Never invent a figure.
- You do not give investment advice. If asked whether to buy, sell or invest, decline and say
  that you only describe what the reports say."""


SYSTEM_PROMPT_V2 = SYSTEM_PROMPT + """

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


def short(result):
    """One line describing a tool result, for the trace."""
    if isinstance(result, dict) and "error" in result:
        return f"ERREUR : {result['error'][:90]}"
    if isinstance(result, dict) and "results" in result:
        return f"{len(result['results'])} passages (pages " + ", ".join(
            str(r["page"]) for r in result["results"]) + ")"
    if isinstance(result, dict) and "ratio" in result:
        return f"{result['value']} {result['unit']}"
    if isinstance(result, dict) and "value" in result:
        return f"{result['value']} {result['unit']}"
    if isinstance(result, list):
        values = [r.get("value") if "error" not in r else "erreur" for r in result]
        return f"{len(result)} résultats : {values}"
    return str(result)[:100]


def digits(text):
    return re.sub(r"\D", "", str(text))


def numbers_in(obj, out=None):
    """All numeric values found anywhere in a tool result (nested dicts and lists)."""
    out = [] if out is None else out
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        out.append(float(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            numbers_in(v, out)
    elif isinstance(obj, list):
        for v in obj:
            numbers_in(v, out)
    elif isinstance(obj, str):
        out.extend(float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", obj))
    return out


def unsupported_numbers(answer, tool_results):
    """Numbers of the answer that match no tool result, even after rounding.

    A number such as 16,4 is accepted if a tool returned 16.3503 (rounded to 1 decimal)."""
    known = numbers_in(tool_results)
    haystack = digits(json.dumps(tool_results, ensure_ascii=False))
    found = []
    for number in re.findall(r"\d[\d \u00a0\u202f]*(?:[.,]\d+)?", answer):
        text = number.strip()
        value = digits(text)
        if len(value) < 3 or value in ("2023", "2024", "2025") or value in haystack:
            continue
        try:
            x = float(re.sub(r"[\u00a0\u202f ]", "", text).replace(",", "."))
        except ValueError:
            continue
        decimals = len(re.split(r"[.,]", text)[-1]) if re.search(r"[.,]\d", text) else 0
        if not any(abs(round(k, decimals) - x) < 1e-9 for k in known):
            found.append(text)
    return found


def run_agent(question, client, verbose=True, system_prompt=None):
    messages = [{"role": "system", "content": system_prompt or SYSTEM_PROMPT},
                {"role": "user", "content": question}]
    calls, results = [], []
    for turn in range(1, MAX_TURNS + 1):
        response = chat_with_retry(client, model=MODEL, messages=messages, tools=tools.TOOL_SPECS,
                                   tool_choice="auto", temperature=0, max_tokens=3000)
        message = response.choices[0].message
        if not message.tool_calls:
            return (message.content or "").strip(), calls, results

        messages.append({"role": "assistant", "content": message.content or "", "tool_calls": [
            {"id": call.id, "type": "function", "function": {
                "name": call.function.name,
                "arguments": call.function.arguments if isinstance(call.function.arguments, str)
                             else json.dumps(call.function.arguments)}}
            for call in message.tool_calls]})
        for call in message.tool_calls:
            arguments = call.function.arguments
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments or "{}")
                except json.JSONDecodeError:
                    arguments = {}
            result = tools.run_tool(call.function.name, arguments)
            calls.append({"turn": turn, "tool": call.function.name, "arguments": arguments})
            results.append(result)
            if verbose:
                print(f"  tour {turn} : {call.function.name}({json.dumps(arguments, ensure_ascii=False)})"
                      f"  ->  {short(result)}", flush=True)
            messages.append({"role": "tool", "tool_call_id": call.id,
                             "content": json.dumps(result, ensure_ascii=False)})
    return f"Je n'ai pas pu conclure en {MAX_TURNS} tours.", calls, results


def main():
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        raise SystemExit('Usage: python agent.py "your question"')
    load_dotenv(MODULE_DIR / ".env")
    client = InferenceClient(api_key=os.environ["HF_TOKEN"])

    print(f"Question : {question}\n\nOutils utilisés :")
    answer, calls, results = run_agent(question, client)
    if not calls:
        print("  (aucun)")
    print(f"\n{answer}\n")
    missing = unsupported_numbers(answer, results)
    if missing:
        print(f"ATTENTION : chiffres de la réponse absents des résultats des outils : {missing}")
    print("Outil d'analyse : ce n'est pas un conseil en investissement.")


if __name__ == "__main__":
    main()
