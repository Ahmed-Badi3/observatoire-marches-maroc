"""Step 2, part D: write the comparison table (eval/results.md) from the result files.

Every number comes from eval/*.csv. Nothing is typed by hand.
"""

import pandas as pd

from extract import MODULE_DIR

EVAL_DIR = MODULE_DIR / "eval"

# This page turned out not to be a clean trap: a footnote describes a real litigation.
INVALID_TRAP = ("maroc_telecom_2024.pdf", 25)


def as_bool(series):
    return series.astype(str) == "True"


def main():
    first = pd.read_csv(EVAL_DIR / "step2_results.csv", dtype=str, keep_default_na=False)
    figures = pd.read_csv(EVAL_DIR / "step2_v1_v2.csv", dtype=str, keep_default_na=False)
    dividends = pd.read_csv(EVAL_DIR / "step2_dividend.csv", dtype=str, keep_default_na=False)
    risks = pd.read_csv(EVAL_DIR / "step2_risks.csv", keep_default_na=False)

    for table in (first, figures, dividends):
        table["match"] = as_bool(table["match"])
    figures["clean"] = as_bool(figures["clean"])
    risks["exact"] = as_bool(risks["exact"])
    risks["fuzzy"] = as_bool(risks["fuzzy"])

    lines = ["# Étape 2 : le modèle sait-il lire un rapport financier ?", ""]
    lines += [
        "Modèle : `openai/gpt-oss-120b`, via Hugging Face (prestataire fixé). Température 0.",
        "Chaque test est répété 3 fois sur les mêmes pages. Les chiffres du modèle sont comparés "
        "au tableau relevé et contrôlé à la main (`data/processed/figures.csv`, `dividends.csv`).",
        "",
        "## Résultats",
        "",
        "| Champ | Consigne | Réponses | Exactes | Propres | Erreurs serveur |",
        "|---|---|---|---|---|---|",
    ]
    lines.append(f"| Chiffre d'affaires et résultat net | essai initial, prestataire automatique | "
                 f"{len(first)} | {first.match.sum()} | n.m. | {(first.error != '').sum()} |")
    for version, group in figures.groupby("version"):
        lines.append(f"| Chiffre d'affaires et résultat net | {version} | {len(group)} | "
                     f"{group.match.sum()} | {group.clean.sum()} | {(group.error != '').sum()} |")
    lines.append(f"| Dividende par action | consigne dédiée | {len(dividends)} | "
                 f"{dividends.match.sum()} | n.m. | {(dividends.error != '').sum()} |")
    unknown = dividends[(dividends.company == "labelvie") & dividends.year.isin(["2023", "2024"])]
    lines += [
        "",
        f"« Exactes » : les chiffres sont les bons. « Propres » : le champ ne contient que le nombre, "
        f"sans unité ni texte collé. Dividende : sur {len(unknown)} réponses où le rapport n'imprime "
        f"pas de dividende par action (Label'Vie 2023 et 2024), le modèle a répondu « je ne sais pas » "
        f"{unknown.match.sum()} fois.",
        "",
        "### Les erreurs de la consigne v1",
        "",
        "| Société | Année | Champ | Attendu | Réponse du modèle |",
        "|---|---|---|---|---|",
    ]
    for row in figures[(figures.version == "v1") & ~figures.match].itertuples():
        lines.append(f"| {row.company} | {row.year} | {row.metric} | {row.expected} | {row.model_answer} |")
    lines += [
        "",
        "La consigne v2 ajoute deux règles : un numéro de note n'est jamais un montant, "
        "et le champ ne contient que le nombre.",
        "",
        "### Les risques",
        "",
    ]

    quoted = risks[risks.n_risks > 0]
    calls = risks.drop_duplicates(["run", "source_file", "page"])
    real = calls[calls.kind == "risk"]
    traps = calls[(calls.kind == "trap") & ~((calls.source_file == INVALID_TRAP[0]) & (calls.page == INVALID_TRAP[1]))]
    lines += [
        "| Mesure | Résultat |",
        "|---|---|",
        f"| Pages avec de vrais risques : appels ayant rendu 3 risques | "
        f"{(real.n_risks == 3).sum()} sur {len(real)} |",
        f"| Phrases de preuve retrouvées mot pour mot | {quoted.exact.sum()} sur {len(quoted)} |",
        f"| Phrases de preuve retrouvées à 85 % des mots au moins | {quoted.fuzzy.sum()} sur {len(quoted)} |",
        f"| Pages pièges valides : appels ayant bien répondu « aucun risque » | "
        f"{(traps.n_risks == 0).sum()} sur {len(traps)} |",
        "",
        "Les phrases non retrouvées mot pour mot viennent des pages à deux colonnes, où l'extraction "
        "du texte mélange les lignes. Le seuil de 85 % est indulgent : il compte les mots présents, "
        "pas leur ordre. Le choix des risques a été relu par une personne : il est jugé cohérent.",
        "",
        "Un des trois pièges était mal conçu (une note de bas de page décrit un vrai litige) : "
        "il est exclu du score. Sur le bilan de Label'Vie, le modèle a une fois pris une ligne "
        "« Provisions pour risques » pour un risque.",
        "",
        "## Ce que ces résultats ne prouvent pas",
        "",
        "- La consigne v2 a été écrite après avoir vu les erreurs sur ces mêmes pages : son score est optimiste.",
        "- Le modèle reçoit la page qui contient la réponse. Retrouver cette page seul est l'objet de l'étape 3.",
        "- Neuf rapports, un seul modèle, un seul prestataire, trois répétitions : c'est un échantillon petit.",
        "- Le corrigé a été relevé avec l'aide d'un assistant IA et contrôlé automatiquement ; "
        "une relecture humaine reste nécessaire. Dans le rapport 2024 de Label'Vie, un tableau contredit "
        "le texte de la même page (page 38 du PDF).",
        "",
        "n.m. : non mesuré.",
    ]
    (EVAL_DIR / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
