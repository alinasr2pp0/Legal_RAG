# ruff: noqa: E402
"""Parse the Egyptian Civil Code PDF into a JSON file of structured articles.

Usage:
    python scripts/data/parse_pdf.py --input data/raw/civil_code.pdf --output data/interim/articles_raw.json
"""

import argparse
import json
import os
import sys

# Add the project's src directory to PYTHONPATH so that internal packages can be imported.
CURRENT_DIR = os.path.abspath(os.path.dirname(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, "..", ".."))
SRC_PATH = os.path.join(PROJECT_ROOT, "src")
if SRC_PATH not in sys.path:
    sys.path.append(SRC_PATH)

from rag.ingestion.parser import CivilCodePdfParser


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse a PDF of the Egyptian Civil Code into JSON.")
    parser.add_argument("--input", required=True, help="Path to the input PDF file.")
    parser.add_argument("--output", required=True, help="Path where the JSON output will be written.")
    args = parser.parse_args()

    articles = CivilCodePdfParser().parse(args.input)
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump([article.model_dump() for article in articles], f, ensure_ascii=False, indent=2)
    print(f"Parsed {len(articles)} articles -> {args.output}")

if __name__ == "__main__":
    main()
