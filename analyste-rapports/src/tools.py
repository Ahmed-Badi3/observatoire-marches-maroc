"""Step 4 tools. Each tool is a plain Python function the model will be able to call.

get_figure : one verified figure (revenue, net income, equity, debt) with its source.
get_ratio  : a ratio computed from verified figures, with every input and its source.
compare    : one ratio for several companies and years.

Nothing is typed by hand here: every number comes from data/processed/figures.csv.
"""

import threading
from pathlib import Path

import pandas as pd

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"

COMPANIES = ["attijariwafa", "maroc_telecom", "labelvie"]
YEARS = [2023, 2024, 2025]
METRICS = ["revenue", "net_income", "equity", "debt"]
RATIOS = ["net_margin_pct", "roe_pct", "gearing"]

# The bank's equity (group share) is the sum of four balance sheet lines.
BANK_EQUITY_PARTS = ["equity_capital", "equity_reserves", "equity_oci", "net_income_in_equity"]
# Debt is the sum of these two lines (not available for the bank).
DEBT_PARTS = ["debt_long_term", "debt_short_term"]

FORMULAS = {
    "net_margin_pct": "net income (group share) / revenue x 100 (net banking income for the bank)",
    "roe_pct": "net income (group share) / average of opening and closing equity (group share) x 100",
    "gearing": "gross debt / closing equity (group share), cash not deducted",
}

_FIGURES = pd.read_csv(PROCESSED_DIR / "figures.csv", dtype={"printed_value": str})


def _lines(company, year, names):
    """The rows of figures.csv for these metric names, or None if one is missing."""
    rows = _FIGURES[(_FIGURES.company == company) & (_FIGURES.year == year)
                    & (_FIGURES.metric.isin(names))]
    if set(rows.metric) != set(names):
        return None
    return [{"metric": r.metric, "year": int(r.year), "value_mmad": float(r.value),
             "printed_value": r.printed_value, "source_file": r.source_file, "page": int(r.page)}
            for r in rows.itertuples()]


def get_figure(company, year, metric):
    """One figure in millions of dirhams, with the line(s) it comes from."""
    if company not in COMPANIES:
        return {"error": f"unknown company '{company}', choose from {COMPANIES}"}
    if metric not in METRICS:
        return {"error": f"unknown metric '{metric}', choose from {METRICS}"}

    if metric == "equity" and company == "attijariwafa":
        names = BANK_EQUITY_PARTS
    elif metric == "debt":
        if company == "attijariwafa":
            return {"error": "debt is not computed for a bank: customer deposits are not financial debt"}
        names = DEBT_PARTS
    else:
        names = [metric]

    lines = _lines(company, year, names)
    if lines is None:
        return {"error": f"no verified figure for {company} {year} {metric}"}
    return {"company": company, "year": year, "metric": metric, "unit": "MMAD",
            "value": sum(line["value_mmad"] for line in lines), "inputs": lines}


def get_ratio(company, year, ratio):
    """A ratio, with its formula, its inputs and the source of every input."""
    if ratio not in RATIOS:
        return {"error": f"unknown ratio '{ratio}', choose from {RATIOS}"}

    needed = {"net_margin_pct": [("revenue", year), ("net_income", year)],
              "roe_pct": [("net_income", year), ("equity", year), ("equity", year - 1)],
              "gearing": [("debt", year), ("equity", year)]}[ratio]
    figures = {}
    for metric, figure_year in needed:
        figure = get_figure(company, figure_year, metric)
        if "error" in figure:
            return {"error": f"{ratio} for {company} {year}: {figure['error']}"}
        figures[(metric, figure_year)] = figure

    if ratio == "net_margin_pct":
        value = figures[("net_income", year)]["value"] / figures[("revenue", year)]["value"] * 100
    elif ratio == "roe_pct":
        average = (figures[("equity", year)]["value"] + figures[("equity", year - 1)]["value"]) / 2
        value = figures[("net_income", year)]["value"] / average * 100
    else:
        value = figures[("debt", year)]["value"] / figures[("equity", year)]["value"]

    return {"company": company, "year": year, "ratio": ratio, "value": round(value, 4),
            "unit": "x" if ratio == "gearing" else "%", "formula": FORMULAS[ratio],
            "inputs": [{"metric": f["metric"], "year": f["year"], "value_mmad": f["value"],
                        "lines": f["inputs"]} for f in figures.values()]}


def compare(companies, years, ratio):
    """One ratio for several companies and years: a list of results, errors included."""
    return [get_ratio(company, year, ratio) for company in companies for year in years]


# ---------------------------------------------------------------------------
# Search tool, and the instructions the model reads to choose a tool.
# ---------------------------------------------------------------------------

_ASSISTANT = None
_LOCK = threading.Lock()


def search_reports(question, company=None, year=None, max_results=6):
    """Passages of the reports closest to the question, each with document and page."""
    global _ASSISTANT
    if company is not None and company not in COMPANIES:
        return {"error": f"unknown company '{company}', choose from {COMPANIES}"}
    if year is not None and year not in YEARS:
        return {"error": f"year must be one of {YEARS}"}
    if _ASSISTANT is None:
        with _LOCK:  # two visitors can arrive together: the first one loads, the others wait
            if _ASSISTANT is None:
                from rag import Assistant  # loaded once, only when the first search happens
                _ASSISTANT = Assistant()
    ids = _ASSISTANT.search(question, company, year, max_results)
    results = []
    for chunk_id in ids:
        chunk = _ASSISTANT.by_id[chunk_id]
        results.append({"company": chunk["company"], "year": int(chunk["year"]),
                        "source_file": chunk["source_file"], "page": int(chunk["page"]),
                        "text": chunk["text"][:900]})
    return {"results": results}


TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "get_ratio",
        "description": (
            "Compute one financial ratio for one company and year from the VERIFIED figures table. "
            "Use it whenever the question asks for a net margin, a return on equity (ROE) or a gearing "
            "(debt / equity). Returns the value, the formula, every input and its document and page. "
            "Never compute a ratio yourself. Available: 3 companies, years 2023 to 2025. "
            "Gearing is not available for the bank."),
        "parameters": {"type": "object", "properties": {
            "company": {"type": "string", "enum": COMPANIES},
            "year": {"type": "integer", "enum": YEARS},
            "ratio": {"type": "string", "enum": RATIOS}},
            "required": ["company", "year", "ratio"]}}},
    {"type": "function", "function": {
        "name": "get_figure",
        "description": (
            "Get one verified figure in millions of dirhams, with its document and page: revenue "
            "(net banking income for the bank), net_income (group share), equity (group share) or debt."),
        "parameters": {"type": "object", "properties": {
            "company": {"type": "string", "enum": COMPANIES},
            "year": {"type": "integer", "enum": YEARS},
            "metric": {"type": "string", "enum": METRICS}},
            "required": ["company", "year", "metric"]}}},
    {"type": "function", "function": {
        "name": "compare",
        "description": (
            "Compute the same ratio for several companies and years at once (use it for comparisons). "
            "Returns one result per company and year, each with its inputs and sources."),
        "parameters": {"type": "object", "properties": {
            "companies": {"type": "array", "items": {"type": "string", "enum": COMPANIES}},
            "years": {"type": "array", "items": {"type": "integer", "enum": YEARS}},
            "ratio": {"type": "string", "enum": RATIOS}},
            "required": ["companies", "years", "ratio"]}}},
    {"type": "function", "function": {
        "name": "search_reports",
        "description": (
            "Search the text of the annual reports and return passages with document and page. "
            "Use it for anything that is NOT a ratio or a verified figure: risks, dividends, "
            "explanations, events, strategy. Give the company and the year whenever the question names them."),
        "parameters": {"type": "object", "properties": {
            "question": {"type": "string", "description": "what to look for, in French"},
            "company": {"type": "string", "enum": COMPANIES},
            "year": {"type": "integer", "enum": YEARS}},
            "required": ["question"]}}},
]

TOOLS = {"get_ratio": get_ratio, "get_figure": get_figure, "compare": compare,
         "search_reports": search_reports}


def run_tool(name, arguments):
    """Run a tool by name. A wrong name or wrong arguments return an error, never a crash."""
    if name not in TOOLS:
        return {"error": f"unknown tool '{name}', choose from {list(TOOLS)}"}
    try:
        return TOOLS[name](**arguments)
    except TypeError as problem:
        return {"error": f"wrong arguments for {name}: {problem}"}
