"""Step 1.3: extract the text of every report, page by page.

Input : data/raw/*.pdf
Output: data/processed/pages.csv (source_file, page, text)
`page` is the page number of the PDF file (the one shown by a PDF reader).
"""

import csv
from pathlib import Path

import pdfplumber

MODULE_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = MODULE_DIR / "data" / "raw"
OUTPUT_FILE = MODULE_DIR / "data" / "processed" / "pages.csv"


def extract_pages(pdf_path):
    """Return one dictionary per page of a PDF."""
    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            rows.append({"source_file": pdf_path.name, "page": number, "text": text})
            page.close()  # free memory, some reports are large
    return rows


def main():
    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=["source_file", "page", "text"])
        writer.writeheader()
        for pdf_path in sorted(RAW_DIR.glob("*.pdf")):
            rows = extract_pages(pdf_path)
            writer.writerows(rows)
            print(f"{pdf_path.name}: {len(rows)} pages")


if __name__ == "__main__":
    main()
