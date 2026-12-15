# Zaban Rework

Two independent applications: a FastAPI backend and a React/Vite frontend.

## Local Docker demo

Run `docker compose up -d --build` from the project root and open
`http://127.0.0.1:8031`. This setup enables the two demo accounts,
binds to localhost by default, and keeps SQLite in the Compose volume.

To view the demo from a phone on the same trusted local network, set
`ZABAN_BIND_IP` to the computer's LAN IP and run
`docker compose up -d --no-deps frontend`. Open that IP on port 8031.
For phone microphone testing, start the LAN HTTPS profile instead:

```powershell
$env:ZABAN_BIND_IP = "127.0.0.1"
$env:ZABAN_LAN_IP = "192.168.1.101"
docker compose --profile lan up -d
docker compose cp https:/data/caddy/pki/authorities/local/root.crt ./zaban-rework-local-ca.crt
```

Transfer the public CA certificate to your test phone directly and install
it as a CA certificate. Then open `https://192.168.1.101:8444` and allow
microphone access. Keep the Caddy data volume to retain the same CA.

## Backend (Python 3.11+)

From `backend/` in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ZABAN_DEMO_USERS = "1"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8030
```

The API runs at `http://127.0.0.1:8030`. Check `/health` for
`{"status":"ok"}` and open `/docs` for the API documentation.

The demo flag seeds `hamze` and `ghanbari` with password `123456`.
Use it only with a local development database: turning the flag off
does not remove accounts that were already seeded.

## Frontend (Node.js 22.12+)

From `frontend/` in a separate terminal:

```powershell
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173`. Run `npm.cmd run build` to type-check
and build the frontend. Vite forwards `/api` to the backend. For a
deployment, serve the frontend and proxy `/api` on the same origin;
set `ZABAN_SECURE_COOKIE=1` on the HTTPS backend.

The conversation saves text and recorded audio per account. A recording
can be previewed, discarded, or sent. Microphone access needs localhost
or trusted HTTPS, including when testing from a phone. The evaluation
page lists saved reports for conversations and opens their message history. New sessions
finish after at least 60 seconds of accepted learner recordings. Typed turns and waiting do
not consume this budget. The final recording is kept whole.
New text and successfully transcribed audio messages receive
text-only replies when AI credentials are configured.

Set `AI_PROVIDER` (`openai` for compatible gateways or `anthropic`),
`AI_API_KEY`, `AI_BASE_URL` and `AI_MODEL` in the backend-only
`.ai.env` file in the project root, then recreate the backend. This file
is excluded from Git and Docker build contexts.

## Local transcription

Docker installs WhisperX with CPU PyTorch and FFmpeg. New audio messages
are queued in the database and processed by one worker with two CPU threads by default.
Set `WHISPERX_WORKERS` or `WHISPERX_CPU_THREADS` to tune CPU usage. Run a single backend process
so it can recover interrupted jobs at startup. The server stores
the transcript and aligned word times in seconds; the chat refreshes
pending messages until the transcript is ready.

The first transcription downloads model weights into the persistent
`whisper-models` volume; recordings are processed locally. Compose
defaults to the `base` model and English. Override `WHISPERX_MODEL`
and `WHISPERX_LANGUAGE` before starting Compose to change them. A backend
run outside Docker also needs imageio-ffmpeg and WhisperX with a
compatible Python and PyTorch; use Docker for the bundled setup.

## Database

The default database is `backend/zaban.sqlite3`. Tables are built from
SQLAlchemy models shared by both engines. To start with a fresh
PostgreSQL database, create it first and then set:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@localhost:5432/zaban"
```

Set this before launching the backend. Startup creates missing tables;
switching the URL does not move existing rows or upgrade existing table
definitions. Use a separate, verified data migration for an existing
SQLite database and introduce schema migrations before changing deployed tables.
