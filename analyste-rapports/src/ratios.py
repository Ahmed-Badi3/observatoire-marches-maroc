"""Step 1.5: compute the ratios and draw three charts.

Input : data/processed/figures.csv
Output: data/processed/ratios.csv and data/processed/charts/*.png

net margin = net income (group share) / revenue (net banking income for the bank)
ROE        = net income (group share) / average equity (group share)
gearing    = gross debt / equity (group share), at year end, not for the bank
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw into files, no window
import matplotlib.pyplot as plt
import pandas as pd

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
CHARTS_DIR = PROCESSED_DIR / "charts"

COMPANIES = {
    "attijariwafa": "Attijariwafa bank",
    "maroc_telecom": "Maroc Telecom",
    "labelvie": "Label'Vie",
}
YEARS = [2023, 2024, 2025]
EQUITY_PARTS = ["equity_capital", "equity_reserves", "equity_oci", "net_income_in_equity"]

BAR_COLOR = "#2A9DB0"  # colours of dashboard/theme_observatoire.json
TEXT_COLOR = "#1F2A37"
MUTED_COLOR = "#5B6675"
LITIGATION_NOTE = (
    "* Maroc Telecom 2024 : résultat réduit par le litige avec Wana Corporate, 6,4 milliards "
    "de dirhams (rapport 2024, page 25 du PDF)."
)


def compute_ratios(figures):
    """Return one row per company and year, with the three ratios."""
    table = figures.pivot(index=["company", "year"], columns="metric", values="value")

    # The bank's equity (group share) is the sum of four balance sheet lines.
    bank_equity = table[EQUITY_PARTS].sum(axis=1, min_count=len(EQUITY_PARTS))
    table["equity"] = table["equity"].fillna(bank_equity)
    table["debt"] = table["debt_long_term"] + table["debt_short_term"]

    previous_equity = table.groupby(level="company")["equity"].shift(1)
    table["net_margin_pct"] = table["net_income"] / table["revenue"] * 100
    table["roe_pct"] = table["net_income"] / ((table["equity"] + previous_equity) / 2) * 100
    table["gearing"] = table["debt"] / table["equity"]

    columns = ["revenue", "net_income", "equity", "debt", "net_margin_pct", "roe_pct", "gearing"]
    return table.loc[table.index.get_level_values("year").isin(YEARS), columns]


def french(value, decimals, suffix):
    return f"{value:.{decimals}f}".replace(".", ",") + suffix


def draw_chart(ratios, column, title, companies, decimals, suffix, note, file_name):
    """One panel per company, same vertical scale, so that heights are comparable."""
    figure, axes = plt.subplots(1, len(companies), figsize=(3.6 * len(companies), 4.2), sharey=True)
    top = ratios.loc[list(companies), column].max() * 1.18

    for axis, company in zip(axes, companies):
        values = ratios.loc[company, column]
        bars = axis.bar([str(year) for year in values.index], values, color=BAR_COLOR, width=0.55)
        labels = [french(value, decimals, suffix) for value in values]
        if company == "maroc_telecom" and column != "gearing":
            labels[YEARS.index(2024)] += " *"
        axis.bar_label(bars, labels=labels, padding=3, color=TEXT_COLOR, fontsize=10)
        axis.set_title(COMPANIES[company], color=TEXT_COLOR, fontsize=11)
        axis.set_ylim(0, top)
        axis.set_yticks([])
        axis.tick_params(axis="x", length=0, labelcolor=MUTED_COLOR)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
        axis.spines["bottom"].set_color("#C9D3DA")

    figure.suptitle(title, color=TEXT_COLOR, fontsize=13, x=0.01, ha="left")
    figure.text(0.01, 0.02, note, color=MUTED_COLOR, fontsize=8.5, ha="left")
    figure.tight_layout(rect=(0, 0.1, 1, 0.93))
    figure.savefig(CHARTS_DIR / file_name, dpi=150)
    plt.close(figure)


def main():
    figures = pd.read_csv(PROCESSED_DIR / "figures.csv")
    ratios = compute_ratios(figures)
    ratios.round(3).to_csv(PROCESSED_DIR / "ratios.csv")

    CHARTS_DIR.mkdir(exist_ok=True)
    draw_chart(ratios, "net_margin_pct", "Marge nette (part du groupe)", COMPANIES, 1, " %",
               "Banque : rapportée au produit net bancaire, non comparable aux deux autres.\n"
               + LITIGATION_NOTE, "net_margin.png")
    draw_chart(ratios, "roe_pct", "Rentabilité des capitaux propres (ROE moyen)", COMPANIES, 1, " %",
               "Résultat net part du groupe / moyenne des capitaux propres d'ouverture et de clôture.\n"
               + LITIGATION_NOTE, "roe.png")
    draw_chart(ratios, "gearing", "Endettement (dette brute / capitaux propres)",
               ["maroc_telecom", "labelvie"], 2, "x",
               "Trésorerie non déduite. Non calculé pour la banque.", "gearing.png")

    print(ratios[["net_margin_pct", "roe_pct", "gearing"]].round(2).to_string())


if __name__ == "__main__":
    main()
