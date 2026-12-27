# AI Study Planner

A study planner for engineering students. Add your subjects (with credits), your free hours and your syllabus,
and it builds a timetable.

- **Normal mode** spreads every topic over the weeks until a "study until" date. Subjects with more credits get more time.
- **Crash mode** studies only the most important topics, ranked by how often they appear in past-year papers.
  No fixed number of days: you choose how much of the past-paper marks to cover.
- **AI import** reads a pasted or uploaded syllabus into units and topics, and matches past-paper questions to topics.
  You always review the result before anything is saved.
- A Today view with a streak, a Week view, missed-session rebalancing, and optional YouTube suggestions per topic.

Stack: FastAPI + PostgreSQL (backend), React + Vite + TypeScript (frontend). Times are Indian Standard Time.

## Run it (any machine)

You need: **Docker** (or OrbStack), **[uv](https://docs.astral.sh/uv/)**, and **Node 20+**.

### 1. Database

```bash
docker compose up -d                                   # Postgres on port 5433
docker compose exec db createdb -U planner planner_test   # only needed to run the tests
```

### 2. Backend

```bash
cd backend
cp .env.example .env
```

Open `backend/.env` and set `SECRET_KEY` to a long random string. This command prints one:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```

Then:

```bash
uv sync                                  # installs Python 3.12 and the dependencies
uv run alembic upgrade head              # creates the tables
uv run uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 3. Frontend

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:5173, sign up, and follow the setup steps (study hours, then subjects).

## Optional keys (free)

Everything works without these, except the features they power. Put them in `backend/.env` yourself and
**restart the backend** (it does not reload `.env`).

| Key | What it turns on | Where to get it |
|---|---|---|
| `OPENROUTER_API_KEY` | Syllabus import and past-paper matching | https://openrouter.ai/keys. Free models: 20 requests/minute, 50/day. |
| `YOUTUBE_API_KEY` | Video suggestions on session cards | Google Cloud Console, enable "YouTube Data API v3". About 100 searches/day free; results are cached. |

Without the YouTube key, "Find videos" links to a YouTube search instead. Without the OpenRouter key you can still add
units and topics by hand, and set topic weights manually.

`OPENROUTER_MODEL` is pinned to one free model (`prime-intellect/intellect-4:free`) and `OPENROUTER_FALLBACK_MODELS`
lists the ones OpenRouter tries if it is busy. Free models come and go, so if the AI step starts failing, pick another
from <https://openrouter.ai/models?q=free> and change these two lines.

**Daily AI limits.** The free OpenRouter key allows only about 50 requests a day, so each student gets
`AI_REQUESTS_PER_USER_PER_DAY` (default 10, resets at midnight IST) and the whole app is capped at
`AI_REQUESTS_PER_DAY_TOTAL` (default 45, resets at midnight UTC like OpenRouter's quota). Every real request counts,
including the automatic retry after an unreadable answer. The import screens show how many are left.

## Tests

```bash
cd backend && uv run pytest        # uses the planner_test database, never your real data
cd frontend && npm run lint && npm run build
```

## After a restart

Start Docker/OrbStack, then `docker compose up -d`, then the backend and frontend commands above. Your data is kept
in a Docker volume.

## Layout

```
backend/app/
  core/       settings, database, security, dependencies
  models/     database tables
  schemas/    request/response shapes
  routers/    HTTP endpoints
  services/   scheduler (pure functions), syllabus + past-paper logic, planning, streaks, videos
  llm/        OpenRouter client behind a small interface
frontend/src/ api/ (client + hooks), pages/, components/, lib/
PLAN.md       the original plan and design decisions
```
