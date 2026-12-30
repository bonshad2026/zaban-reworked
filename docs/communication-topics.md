# Communication topics

The shared vocabulary categories and Oxford item allowed values are defined in
`context.py` at the project root. Oxford items use one category in `topic`, and
communication subtopics use a JSON array of categories. The ORM validates both
against the shared list; direct SQL and bulk writes bypass ORM validation for
subtopic JSON values.

`communication_topics` and `communication_subtopics` are created at startup.
They are initially empty. `download/cefr-communication-topics.json` contains
proposed topics, not an official CEFR list; creating tables does not import it.
To import them into the Docker SQLite database, first make a SQLite backup and
ensure the backend is running, then run from the project root:

```powershell
docker compose cp scripts/import_communication_topics.py backend:/tmp/import_communication_topics.py
docker compose cp download/cefr-communication-topics.json backend:/tmp/cefr-communication-topics.json
docker compose cp download/communication-subtopics-fa.tsv backend:/tmp/communication-subtopics-fa.tsv
docker compose cp context.py backend:/tmp/context.py
docker compose exec -T -w /tmp backend python /tmp/import_communication_topics.py /data/zaban.sqlite3 /tmp/cefr-communication-topics.json /tmp/communication-subtopics-fa.tsv
```

The import validates categories, preserves existing data, and can be rerun.
It stops and rolls back if a matching topic or subtopic conflicts. Refresh
`zaban-copy.sqlite3` using `refresh-sqlite-viewer.exe` to see the changes in VS Code.
Persian subtopic titles are maintained in the TSV file and stored in
`communication_subtopics.title_fa`; the import adds this column when needed.

The authenticated sessions page lists topics and subtopics in ID order. Completed
subtopics are stored per user in `communication_progress`; this view does not yet
connect conversation activity to progress or offer a way to change it. The local
`ghanbari` account has sample progress in the existing Docker database only.

Existing database check constraints are not automatically migrated when values
in `context.py` change. A schema migration is necessary when extending allowed
values in an existing database. Rebuild the backend image after changing the
context file or the database models.
