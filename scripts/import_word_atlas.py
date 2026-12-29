import argparse
import json
import sqlite3
from collections import Counter
from pathlib import Path


ROLES = {
    "n.": "noun", "v.": "verb", "adj.": "adjective", "adv.": "adverb",
    "prep.": "preposition", "pron.": "pronoun", "conj.": "conjunction",
    "det.": "determiner", "num.": "number", "int.": "exclamation",
}
TOPICS = (
    "education", "daily", "health", "society", "arts", "travel", "thinking",
    "nature", "city", "work", "emotion", "economy", "technology", "media",
    "sport", "history", "government", "science", "environment",
)
COLUMNS = {
    "pronunciation_uk": "TEXT", "pronunciation_us": "TEXT", "senses": "JSON",
    "examples": "JSON", "collocations": "JSON", "word_family": "JSON",
    "synonyms": "JSON", "antonyms": "JSON", "learning_tip": "TEXT",
    "topic": "VARCHAR(20) CHECK (topic IN (" + ", ".join(repr(topic) for topic in TOPICS) + "))",
    "note": "TEXT",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    if not args.database.is_file():
        raise FileNotFoundError(args.database)
    entries = json.loads(args.input.read_text(encoding="utf-8"))
    atlas = {entry["w"].casefold(): entry for entry in entries}
    if len(atlas) != len(entries):
        raise ValueError("Word Atlas contains duplicate case-insensitive words")
    counts = Counter()
    matched = set()
    with sqlite3.connect(args.database) as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = {row[1] for row in connection.execute("PRAGMA table_info(oxford_items)")}
        if not existing:
            raise ValueError("oxford_items table does not exist")
        for name, sql_type in COLUMNS.items():
            if name not in existing:
                connection.execute(f"ALTER TABLE oxford_items ADD COLUMN {name} {sql_type}")
        rows = connection.execute("SELECT id, value, item_type, grammatical_role FROM oxford_items").fetchall()
        for row_id, value, item_type, role in rows:
            entry = atlas.get(value.casefold())
            if entry is None:
                counts["no_word_match"] += 1
                continue
            if item_type != "word" or role is None:
                counts["no_supported_role"] += 1
                continue
            senses = [
                {"pos": sense["pos"], "translation_fa": sense["zh"], "definition_en": sense["en"]}
                for sense in entry["senses"] if ROLES.get(sense["pos"]) == role
            ]
            if not senses:
                counts["no_role_match"] += 1
                continue
            if entry["topic"] not in TOPICS:
                raise ValueError(f"Unknown topic: {entry['topic']}")
            data = (
                entry["uk"], entry["us"],
                json.dumps(senses, ensure_ascii=False),
                json.dumps([{"en": example["en"], "fa": example["zh"]} for example in entry["ex"]], ensure_ascii=False),
                *(json.dumps(entry[key], ensure_ascii=False) for key in ("col", "fam", "syn", "ant")),
                entry["tip"] or None, entry["topic"], entry["note"] or None, row_id,
            )
            connection.execute(
                "UPDATE oxford_items SET pronunciation_uk=?, pronunciation_us=?, senses=?, examples=?, "
                "collocations=?, word_family=?, synonyms=?, antonyms=?, learning_tip=?, topic=?, note=? WHERE id=?",
                data,
            )
            counts["updated_rows"] += 1
            matched.add(value.casefold())
    counts["matched_atlas_words"] = len(matched)
    counts["unmatched_atlas_words"] = len(entries) - len(matched)
    print(json.dumps(counts, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
