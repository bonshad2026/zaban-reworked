# Communication topics

The shared vocabulary categories and Oxford item allowed values are defined in
`context.py` at the project root. Oxford items use one category in `topic`, and
communication subtopics use a JSON array of categories. The ORM validates both
against the shared list; direct SQL and bulk writes bypass ORM validation for
subtopic JSON values.

`communication_topics` and `communication_subtopics` are created at startup.
They are initially empty. `download/cefr-communication-topics.json` contains
the proposed source data; creating tables does not import that file.

Existing database check constraints are not automatically migrated when values
in `context.py` change. A schema migration is necessary when extending allowed
values in an existing database. Rebuild the backend image after changing the
context file or the database models.
