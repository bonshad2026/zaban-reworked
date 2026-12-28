import argparse
import json
import sqlite3
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    if not args.database.is_file():
        raise FileNotFoundError(f"Database not found: {args.database}")
    rows = json.loads(args.input.read_text(encoding="utf-8"))
    inserted = Counter()
    skipped = Counter()
    with sqlite3.connect(args.database) as connection:
        for row in rows:
            values = tuple(row[key] for key in ("value", "item_type", "grammatical_role", "level", "source"))
            cursor = connection.execute(
                "INSERT INTO oxford_items (value, item_type, grammatical_role, level, source) "
                "SELECT ?, ?, ?, ?, ? WHERE NOT EXISTS ("
                "SELECT 1 FROM oxford_items WHERE value = ? AND item_type = ? "
                "AND grammatical_role IS ? AND level IS ? AND source = ?)",
                values + values,
            )
            (inserted if cursor.rowcount else skipped)[row["source"]] += 1
    print(f"Inserted: {dict(inserted)}; existing or duplicate: {dict(skipped)}")


if __name__ == "__main__":
    main()
