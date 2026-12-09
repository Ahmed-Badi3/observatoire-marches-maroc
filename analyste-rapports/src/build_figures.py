"""Step 1.4: build the table of key figures, each one with its source.

The figures were read from the consolidated statements and typed here exactly as
printed. The script then checks every one of them:
  1. the printed number must appear on the cited page (data/processed/pages.csv);
  2. when the next year's report is available, its comparative column must show
     the same number (otherwise the figure may have been restated).

Output: data/processed/figures.csv
"""

from pathlib import Path

import pandas as pd

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"

# Number of printed units in one million dirhams.
PER_MILLION = {"attijariwafa": 1_000, "maroc_telecom": 1, "labelvie": 1_000_000}

# Metric -> exact label in the report.
LABELS = {
    "attijariwafa": {
        "revenue": "Produit net bancaire",
        "net_income": "Résultat net part du groupe",
        # Equity (group share) is not printed as one line: it is the sum of these.
        "equity_capital": "Capital et réserves liées",
        "equity_reserves": "Réserves consolidées, part du groupe",
        "equity_oci": "Gains et pertes en capitaux propres, part du groupe",
        "net_income_in_equity": "Résultat net de l'exercice, part du groupe",
    },
    "maroc_telecom": {
        "revenue": "Chiffre d'affaires",
        "net_income": "Résultat net part du groupe",
        "equity": "Capitaux propres, part du groupe",
        "debt_long_term": "Emprunts et autres passifs financiers à long terme",
        "debt_short_term": "Emprunts et autres passifs financiers à court terme",
    },
    "labelvie": {
        "revenue": "Chiffre d'affaires",
        "net_income": "Résultat net part du groupe",
        "equity": "Total des capitaux propres (A), hors intérêts minoritaires",
        "debt_long_term": "Dettes de financement",
        "debt_short_term": "Crédits de trésorerie",
    },
}

# (company, year, page of the report of that year, {metric: printed value})
# For 2022 (needed for the average ROE), the page belongs to the 2023 report.
ENTRIES = [
    ("attijariwafa", 2022, 96, {"equity_capital": "14 646 116", "equity_reserves": "33 637 604",
                                "equity_oci": "381 900", "net_income_in_equity": "6 102 598"}),
    ("attijariwafa", 2023, 97, {"revenue": "29 942 723", "net_income": "7 507 605"}),
    ("attijariwafa", 2023, 96, {"equity_capital": "14 646 116", "equity_reserves": "35 291 074",
                                "equity_oci": "392 033", "net_income_in_equity": "7 507 605"}),
    ("attijariwafa", 2024, 96, {"revenue": "34 507 117", "net_income": "9 504 486"}),
    ("attijariwafa", 2024, 95, {"equity_capital": "14 646 116", "equity_reserves": "37 791 270",
                                "equity_oci": "514 260", "net_income_in_equity": "9 504 486"}),
    ("attijariwafa", 2025, 96, {"revenue": "34 921 384", "net_income": "10 644 852"}),
    ("attijariwafa", 2025, 95, {"equity_capital": "14 655 001", "equity_reserves": "43 422 960",
                                "equity_oci": "708 456", "net_income_in_equity": "10 644 852"}),

    ("maroc_telecom", 2022, 160, {"equity": "13 895"}),
    ("maroc_telecom", 2023, 161, {"revenue": "36 786", "net_income": "5 283"}),
    ("maroc_telecom", 2023, 160, {"equity": "17 126", "debt_long_term": "4 180",
                                  "debt_short_term": "13 228"}),
    ("maroc_telecom", 2024, 25, {"revenue": "36 699", "net_income": "1 801"}),
    ("maroc_telecom", 2024, 24, {"equity": "14 908", "debt_long_term": "5 630",
                                 "debt_short_term": "18 812"}),
    ("maroc_telecom", 2025, 24, {"revenue": "36 681", "net_income": "6 968"}),
    ("maroc_telecom", 2025, 23, {"equity": "20 478", "debt_long_term": "10 449",
                                 "debt_short_term": "9 154"}),

    ("labelvie", 2022, 36, {"equity": "2.884.182.933,91"}),
    ("labelvie", 2023, 36, {"revenue": "15.799.874.000,68", "net_income": "507.674.596,00",
                            "equity": "3.147.874.373,95", "debt_long_term": "4.853.355.926,55",
                            "debt_short_term": "240.000.000,00"}),
    ("labelvie", 2024, 43, {"revenue": "16.417.976.508,23", "net_income": "541.805.227,22",
                            "equity": "3.409.746.949,01", "debt_long_term": "5.723.611.615,42",
                            "debt_short_term": "500.000.000,00"}),
    ("labelvie", 2025, 54, {"revenue": "18.534.397.910,76", "net_income": "578.790.600,36",
                            "equity": "3.670.153.999,90", "debt_long_term": "6.391.365.262,29",
                            "debt_short_term": "650.000.000,00"}),
]


def to_number(printed):
    """Turn a printed number ('14 646 116' or '2.884.182.933,91') into a float."""
    return float(printed.replace(" ", "").replace(".", "").replace(",", "."))


def main():
    pages = pd.read_csv(PROCESSED_DIR / "pages.csv").fillna({"text": ""})
    page_text = {(row.source_file, row.page): row.text for row in pages.itertuples()}

    def found_in_report(file_name, printed):
        return any(printed in text for (name, _), text in page_text.items() if name == file_name)

    rows = []
    for company, year, page, values in ENTRIES:
        source_file = f"{company}_{max(year, 2023)}.pdf"
        next_file = f"{company}_{year + 1}.pdf"
        for metric, printed in values.items():
            on_page = printed in page_text[(source_file, page)]
            if year < 2023 or year == 2025:
                next_report = "not applicable"
            else:
                next_report = "same" if found_in_report(next_file, printed) else "NOT FOUND"
            rows.append({
                "company": company,
                "year": year,
                "metric": metric,
                "value": round(to_number(printed) / PER_MILLION[company], 3),
                "unit": "MMAD",
                "source_file": source_file,
                "page": page,
                "label": LABELS[company][metric],
                "printed_value": printed,
                "found_on_page": on_page,
                "next_report": next_report,
            })

    figures = pd.DataFrame(rows)
    figures.to_csv(PROCESSED_DIR / "figures.csv", index=False)

    print(f"{len(figures)} figures written")
    print(f"found on the cited page: {figures.found_on_page.sum()} / {len(figures)}")
    print(figures.next_report.value_counts().to_string())
    problems = figures[~figures.found_on_page | (figures.next_report == "NOT FOUND")]
    if len(problems):
        print(problems[["company", "year", "metric", "printed_value", "page"]].to_string(index=False))


if __name__ == "__main__":
    main()
