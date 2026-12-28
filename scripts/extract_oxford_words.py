import argparse
import json
import re
from collections import Counter
from pathlib import Path

import pymupdf


ROLE_NAMES = {
    "n": "noun", "noun": "noun", "v": "verb", "adj": "adjective", "adv": "adverb",
    "pron": "pronoun", "prep": "preposition", "conj": "conjunction",
    "det": "determiner", "exclam": "exclamation", "number": "number",
    "indefinite article": "indefinite_article", "definite article": "definite_article",
    "modal v": "modal_verb", "auxiliary v": "auxiliary_verb", "linking v": "linking_verb",
    "infinitive marker": None,
}
ROLE_PATTERN = re.compile(
    r"^(.*?)\s+((?:(?:n|noun|v|adj|adv|pron|prep|conj|det|exclam)\."
    r"|number|modal v\.|auxiliary v\.|linking v\.|indefinite article"
    r"|definite article|infinitive marker)(?:[\s,./]+.*)?)$"
)
ROOT = Path(__file__).resolve().parents[1]
FILES = (
    ("Oxford-3000-by-CEFR.pdf", "oxford_3000"),
    ("Oxford-5000-by-CEFR.pdf", "oxford_5000"),
)


def extract(path, source):
    rows = []
    warnings = []
    level = None
    document = pymupdf.open(path)
    for page_number, page in enumerate(document, 1):
        lines = [" ".join(line.split()) for line in page.get_text().splitlines()]
        index = 0
        while index < len(lines):
            line = lines[index]
            index += 1
            if not line or line.startswith(("©", "The Oxford ")) or re.fullmatch(r"\d+ / \d+", line):
                continue
            if line.startswith(("3000, it includes", "The Oxford 3000 is", "The Oxford 5000 is")):
                continue
            if re.fullmatch(r"[ABC][12]", line):
                level = line
                continue
            if line.endswith((",", "/")) and index < len(lines):
                line += " " + lines[index]
                index += 1
            match = ROLE_PATTERN.fullmatch(line)
            if not match or not level:
                raise ValueError(f"Unrecognized line in {path.name}, page {page_number}: {line!r}")
            value = re.sub(r"\s*\([^)]*\)", "", match.group(1)).strip()
            value = re.sub(r"(?<=[A-Za-z])\d+$", "", value)
            raw_roles = match.group(2).replace(".", "")
            values = ["a", "an"] if value == "a, an" else [value]
            for role in re.split(r"\s*[,/]\s*", raw_roles):
                role = role.strip()
                if role not in ROLE_NAMES:
                    raise ValueError(f"Unknown role in {path.name}, page {page_number}: {role!r}")
                if ROLE_NAMES[role] is None:
                    warnings.append(f"{path.name}, page {page_number}: {value!r} has unsupported role {role!r}")
                for word in values:
                    rows.append({
                        "value": word,
                        "item_type": "word",
                        "grammatical_role": ROLE_NAMES[role],
                        "level": level,
                        "source": source,
                    })
    return rows, warnings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    for filename, source in FILES:
        extracted, warnings = extract(ROOT / "download" / filename, source)
        rows.extend(extracted)
        print(f"{filename}: {len(extracted)} rows; levels {dict(Counter(row['level'] for row in extracted))}")
        for warning in warnings:
            print(f"WARNING: {warning}")
    args.output.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
