"""Step 3.1: cut every page into small chunks, keeping file and page for each chunk.

Input : data/processed/pages.csv
Output: data/processed/chunks.csv
        chunk_id, source_file, company, year, page, text, embed_text
"""

import re
from pathlib import Path

import pandas as pd

import variant

MODULE_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = MODULE_DIR / "data" / "processed"

CHUNK_SIZE = 1200   # target size, in characters (about 300 words)
OVERLAP = 200       # characters repeated at the start of the next chunk
MIN_PAGE_CHARS = 100  # pages with less text are covers or photos

COMPANY_NAMES = {
    "attijariwafa": "Attijariwafa bank",
    "maroc_telecom": "Maroc Telecom",
    "labelvie": "Label'Vie",
}


def split_page(text, size=CHUNK_SIZE, overlap=OVERLAP):
    """Cut one page into chunks, always between two lines, never in the middle of one."""
    chunks, current = [], ""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if current and len(current) + len(line) + 1 > size:
            chunks.append(current)
            current = current[-overlap:].split(" ", 1)[-1]  # restart on a whole word
        current = f"{current}\n{line}" if current else line
    if current:
        chunks.append(current)
    return chunks


def main():
    suffix = variant.suffix()  # "_800" -> chunks of 800 characters
    size = int(suffix[1:]) if suffix else CHUNK_SIZE
    overlap = size // 6 if suffix else OVERLAP
    pages = pd.read_csv(PROCESSED_DIR / "pages.csv").fillna({"text": ""})

    rows = []
    for page in pages.itertuples():
        if len(page.text.strip()) < MIN_PAGE_CHARS:
            continue
        slug, year = re.fullmatch(r"(.+)_(\d{4})\.pdf", page.source_file).groups()
        for number, text in enumerate(split_page(page.text, size, overlap), start=1):
            header = f"[{COMPANY_NAMES[slug]}, exercice {year}, page {page.page}]"
            rows.append({
                "chunk_id": f"{slug}_{year}_p{page.page}_{number}",
                "source_file": page.source_file,
                "company": slug,
                "year": int(year),
                "page": page.page,
                "text": text,
                "embed_text": f"{header}\n{text}",  # what will be turned into numbers
            })

    chunks = pd.DataFrame(rows)
    chunks.to_csv(PROCESSED_DIR / f"chunks{suffix}.csv", index=False)

    sizes = chunks.text.str.len()
    print(f"pages read: {len(pages)}, pages skipped (almost empty): "
          f"{int((pages.text.str.strip().str.len() < MIN_PAGE_CHARS).sum())}")
    print(f"chunks: {len(chunks)}")
    print(f"size in characters: min {sizes.min()}, median {int(sizes.median())}, max {sizes.max()}")
    print(chunks.groupby("source_file").size().to_string())


if __name__ == "__main__":
    main()
