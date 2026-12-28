# Project guide

- This project has a FastAPI/SQLAlchemy backend in `backend/` and a React/Vite frontend in `frontend/`; see `README.md` for setup.
- The supported execution mode is Docker Compose. The shared `compose.yaml` uses the Docker volume `demo-data` and `sqlite:////data/zaban.sqlite3`. PostgreSQL is also supported through the optional Compose configuration.
- The Oxford vocabulary feature is documented in `docs/oxford-items.md`. The shared SQLite database has Oxford 3000 and 5000 entries and 750 main Phrase List entries imported. Other databases are not populated automatically.
- The downloaded Oxford PDFs are in `download/`. Preserve source distinctions, do not invent missing roles or levels, and review Oxford licensing before bulk use or redistribution.
- See `docs/sqlite-vscode.md` for viewing a consistent SQLite snapshot in VS Code. A snapshot is not the live database.
- See the opening section of `docs/HANDOFF.md` for current implementation status and follow-up work. On Windows, `start-docker.exe` rebuilds and recreates the Compose services while retaining the Docker database volume.
- On Windows, `refresh-sqlite-viewer.exe` creates the SQLite snapshot. Both launchers' maintainable C# sources are in `scripts/`. Fresh databases are not populated automatically.
