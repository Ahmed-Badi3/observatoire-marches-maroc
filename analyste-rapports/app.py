"""Step 6.1: the web page. Type a question, see the answer and the tools the agent used.

    python app.py        # then open http://127.0.0.1:7860

Analysis tool, not investment advice. Data: public annual reports 2023-2025 of
Attijariwafa bank, Maroc Telecom and Label'Vie (consolidated accounts).
"""

import os
import sys
import time
from collections import deque
from pathlib import Path

import threading

import gradio as gr
from dotenv import load_dotenv
from huggingface_hub import InferenceClient

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

import agent  # noqa: E402  (needs the path above)

MAX_QUESTION_CHARS = 400
MAX_PER_MINUTE = 6  # all visitors together: protects the Hugging Face credit
recent_calls = deque()

DISCLAIMER = ("Outil d'analyse à but pédagogique : ce n'est pas un conseil en investissement. "
              "Les réponses peuvent contenir des erreurs : vérifiez le chiffre à la page citée.")

EXAMPLES = [
    "Compare la marge nette de Label'Vie et de Maroc Telecom sur 3 ans et cite les passages d'où viennent les chiffres.",
    "Quel est le ROE de Maroc Telecom en 2025 ?",
    "Quels risques réglementaires Maroc Telecom mentionne-t-il en 2023 ?",
    "Quel est le dividende par action d'Attijariwafa bank pour 2024 ?",
]

_client = None


def warm_up():
    """Load the search index once at start, so the first visitor does not wait 45 s."""
    try:
        agent.tools.search_reports("test", company="labelvie", year=2025, max_results=1)
    except Exception:
        pass


threading.Thread(target=warm_up, daemon=True).start()


def get_client():
    global _client
    if _client is None:
        _client = InferenceClient(api_key=os.environ["HF_TOKEN"])
    return _client


def too_many_calls():
    now = time.time()
    while recent_calls and now - recent_calls[0] > 60:
        recent_calls.popleft()
    if len(recent_calls) >= MAX_PER_MINUTE:
        return True
    recent_calls.append(now)
    return False


def ask(question):
    yield "⏳ L'agent travaille (en général 5 à 25 secondes)…", ""
    question = (question or "").strip()
    if not question:
        yield "Écrivez une question.", ""
        return
    if len(question) > MAX_QUESTION_CHARS:
        yield f"Question trop longue (maximum {MAX_QUESTION_CHARS} caractères).", ""
        return
    if too_many_calls():
        yield "Trop de questions en ce moment. Réessayez dans une minute.", ""
        return
    try:
        answer, calls, results = agent.run_agent(question, get_client(), verbose=False,
                                                system_prompt=agent.SYSTEM_PROMPT_V2)
    except Exception as error:  # network, quota, provider down
        yield f"Le service est indisponible pour le moment ({type(error).__name__}). Réessayez plus tard.", ""
        return

    if calls:
        trace = "\n".join(f"{c['turn']}. `{c['tool']}` {c['arguments']}  →  {agent.short(r)}"
                          for c, r in zip(calls, results))
    else:
        trace = "Aucun outil appelé."
    missing = agent.unsupported_numbers(answer, results)
    if missing:
        answer += (f"\n\n⚠️ Ces chiffres ne se retrouvent pas dans les résultats des outils : "
                   f"{', '.join(missing)}. Vérifiez-les dans le rapport.")
    yield answer, trace
    return


with gr.Blocks(title="Analyste IA des rapports financiers") as demo:
    gr.Markdown("# Analyste IA des rapports financiers\n"
                "Posez une question sur les rapports annuels 2023-2025 d'**Attijariwafa bank**, "
                "**Maroc Telecom** et **Label'Vie**. Chaque chiffre vient avec son fichier et sa page.")
    question = gr.Textbox(label="Votre question", lines=2, max_length=MAX_QUESTION_CHARS)
    button = gr.Button("Poser la question", variant="primary")
    answer = gr.Markdown(label="Réponse")
    gr.Markdown("**Outils utilisés par l'agent**")
    trace = gr.Markdown()
    gr.Examples(examples=EXAMPLES, inputs=question)
    gr.Markdown(f"*{DISCLAIMER}*")
    button.click(ask, inputs=question, outputs=[answer, trace])
    question.submit(ask, inputs=question, outputs=[answer, trace])

if __name__ == "__main__":
    demo.launch()
