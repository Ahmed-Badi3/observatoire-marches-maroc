"""Which version of the data to use: "" (default, 1200-character chunks) or e.g. "_800".

Usage:  python script.py _800   -> files chunks_800.csv, embeddings_800.npy, chroma_800/
"""

import sys


def suffix():
    return sys.argv[1] if len(sys.argv) > 1 else ""
