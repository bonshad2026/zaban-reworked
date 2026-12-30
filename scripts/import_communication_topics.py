import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path.cwd()))
from context import VOCABULARY_CATEGORIES


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("input", type=Path)
    parser.add_argument("translations", type=Path)
    args = parser.parse_args()
    if not args.database.is_file():
        raise FileNotFoundError(args.database)
    topics = json.loads(args.input.read_text(encoding="utf-8"))["topics"]
    with args.translations.open(encoding="utf-8", newline="") as file:
        translation_rows = list(csv.reader(file, delimiter="\t"))
    if any(len(row) != 2 or not all(row) for row in translation_rows):
        raise ValueError("Invalid translation file")
    translations = dict(translation_rows)
    if len(translations) != len(translation_rows):
        raise ValueError("Duplicate translation title")
    topic_ids = set()
    source_titles = set()
    for topic in topics:
        if topic["id"] in topic_ids:
            raise ValueError(f"Duplicate topic ID: {topic['id']}")
        topic_ids.add(topic["id"])
        titles = set()
        for subtopic in topic["subtopics"]:
            source_titles.add(subtopic["title"])
            if subtopic["title"] in titles:
                raise ValueError(f"Duplicate subtopic: {subtopic['title']}")
            titles.add(subtopic["title"])
            categories = subtopic["categories"]
            if not isinstance(categories, list) or any(category not in VOCABULARY_CATEGORIES for category in categories):
                raise ValueError(f"Invalid categories for {subtopic['title']}")
    if source_titles != set(translations):
        raise ValueError(f"Translation titles do not match source: missing={source_titles - set(translations)}, extra={set(translations) - source_titles}")

    inserted_topics = inserted_subtopics = 0
    with sqlite3.connect(args.database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")
        columns = {row[1] for row in connection.execute("PRAGMA table_info(communication_subtopics)")}
        if "title_fa" not in columns:
            connection.execute("ALTER TABLE communication_subtopics ADD COLUMN title_fa TEXT")
        for topic in topics:
            existing = connection.execute(
                "SELECT title, title_fa FROM communication_topics WHERE id = ?", (topic["id"],)
            ).fetchone()
            expected = (topic["topic"], topic["topic_fa"])
            if existing is None:
                connection.execute("INSERT INTO communication_topics (id, title, title_fa) VALUES (?, ?, ?)", (topic["id"], *expected))
                inserted_topics += 1
            elif existing != expected:
                raise ValueError(f"Topic ID {topic['id']} conflicts with existing data")
            for subtopic in topic["subtopics"]:
                existing = connection.execute(
                    "SELECT categories, title_fa FROM communication_subtopics WHERE topic_id = ? AND title = ?",
                    (topic["id"], subtopic["title"]),
                ).fetchall()
                if len(existing) > 1 or (existing and json.loads(existing[0][0]) != subtopic["categories"]):
                    raise ValueError(f"Subtopic conflicts with existing data: {subtopic['title']}")
                if not existing:
                    connection.execute(
                        "INSERT INTO communication_subtopics (topic_id, title, categories, title_fa) VALUES (?, ?, ?, ?)",
                        (topic["id"], subtopic["title"], json.dumps(subtopic["categories"], ensure_ascii=False), translations[subtopic["title"]]),
                    )
                    inserted_subtopics += 1
                elif existing[0][1] is None:
                    connection.execute(
                        "UPDATE communication_subtopics SET title_fa = ? WHERE topic_id = ? AND title = ?",
                        (translations[subtopic["title"]], topic["id"], subtopic["title"]),
                    )
                elif existing[0][1] != translations[subtopic["title"]]:
                    raise ValueError(f"Translation conflicts with existing data: {subtopic['title']}")
    print(f"Inserted {inserted_topics} topics and {inserted_subtopics} subtopics")


if __name__ == "__main__":
    main()
