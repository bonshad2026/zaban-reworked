import argparse
import json
import re
from collections import Counter
from pathlib import Path

import pymupdf


ROOT = Path(__file__).resolve().parents[1]
COLUMN_STARTS = (42.52, 173.08, 303.64, 434.20)


def extract(path):
    rows = []
    level = None
    document = pymupdf.open(path)
    for page in document:
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                spans = line["spans"]
                text = " ".join("".join(span["text"] for span in spans).split())
                if re.fullmatch(r"[ABC][12]", text) and spans[0]["font"] == "UtopiaStd-Bold":
                    level = text
                elif spans[0]["font"] == "MyriadPro-Regular" and any(
                    abs(line["bbox"][0] - column) < 1 for column in COLUMN_STARTS
                ):
                    if not level or len(spans) != 1:
                        raise ValueError(f"Unexpected entry on page {page.number + 1}: {text!r}")
                    rows.append({
                        "value": text,
                        "item_type": "phrase",
                        "grammatical_role": None,
                        "level": level,
                        "source": "oxford_phrase_list",
                    })
    if len(rows) != 750:
        raise ValueError(f"Expected 750 main entries, found {len(rows)}; inspect the PDF version")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = extract(ROOT / "download" / "Oxford-Phrase-List.pdf")
    args.output.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(f"Extracted {len(rows)} main entries; levels {dict(Counter(row['level'] for row in rows))}")


if __name__ == "__main__":
    main()
