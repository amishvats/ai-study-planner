# AI Study Planner — Implementation Plan

Turns syllabi + past year papers (PYQs) into a realistic, credit-weighted study timetable that
works around a student's college hours. Two modes: **Normal** (balanced coverage) and **Crash**
(PYQ-frequency first, with YouTube revision links).

---

## 0. Changes to the original blueprint

The blueprint is solid. These changes close gaps that would otherwise surface mid-build:

| # | Change | Why |
|---|--------|-----|
| 1 | Add `estimated_minutes` and `difficulty` to `topics` | The scheduler can't pack topics into slots without a duration. The LLM estimates it during parsing; the user can edit it. |
| 2 | Add a `pyq_matches` table (topic ↔ PYQ doc, question text, year, marks) | A bare counter on `topics` double-counts when a PYQ is re-uploaded or re-parsed. Derive `pyq_score` from matches instead (recompute, don't increment). Also lets Crash Mode show "asked in 2021, 2023 (10 marks)". |
| 3 | Move YouTube cache to a shared `video_cache` table keyed by normalized query | Topics are per-user, so 50 students in the same university all burn quota on "Dijkstra's algorithm". YouTube `search.list` costs 100 units of a 10k/day default quota, roughly 100 searches a day. Share the cache across users and fetch lazily, only when a topic shows up in Crash view. |
| 4 | Send PDFs straight to the LLM (native PDF/vision input) instead of relying on text extraction alone | Many university PYQs are scanned images. `pypdf` returns empty text for those. Use text extraction as the fast path and fall back to sending the PDF itself. |
| 5 | Run parsing as a background job and show its status in the UI | LLM parsing takes 10–60s. Use FastAPI `BackgroundTasks` for the MVP; `uploaded_documents.status` (`pending → parsing → parsed / failed`) is already in the schema. |
| 6 | Add a review step after parsing | LLM output will sometimes be wrong. Let the student edit or merge units and topics before generating a plan. This matters a lot for trust. |
| 7 | Store `availability` as structured weekly blocks, and calculate every date in one fixed app timezone (`Asia/Kolkata`, `APP_TZ` in config) | The app targets India only, so no per-user timezone is needed. Streaks and "today" must still use IST, not the server's clock. |
| 8 | Reschedule by re-running the scheduler on remaining topics, not by shifting sessions | Shifting single sessions eventually piles everything onto exam eve. Regenerating future sessions (keeping completed ones fixed) is simpler and stays balanced. |
| 9 | Keep the scheduler a **pure function** (no DB, no I/O) | It's the core IP. Pure inputs → outputs makes it trivially unit-testable. |
| 10 | `exam_date` is optional. Normal mode plans toward a student-chosen `study_until` date, and Crash mode has no fixed number of days | Students often don't know their exam date. Crash mode is "study only what matters", so its length should be an output, not an input. |

---

## 1. Final stack

- **Backend:** Python 3.12, FastAPI, async SQLAlchemy 2.x + asyncpg, Alembic, Pydantic v2, `uv` for deps
- **DB:** PostgreSQL 16 (via `docker-compose`)
- **Auth:** JWT access token (short-lived) + bcrypt/argon2 password hashing
- **LLM:** Claude (e.g. `claude-sonnet-5-6`) with structured output validated against Pydantic schemas, behind a thin `LLMClient` interface so the provider can be swapped
- **PDF:** `pypdf` for text, with native PDF input to the LLM as the fallback
- **Video:** YouTube Data API v3 (`httpx` async client)
- **Frontend:** React + Vite + TypeScript, React Router, TanStack Query, plain CSS modules
- **Testing:** pytest + pytest-asyncio + httpx `AsyncClient`, test DB in Docker. Vitest on the frontend.

---

## 2. Folder structure

```
ai-study-planner/
├── docker-compose.yml          # postgres (+ optional backend)
├── .env.example
├── backend/
│   ├── pyproject.toml
│   ├── alembic/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/        # config.py, db.py, security.py, deps.py
│   │   ├── models/      # SQLAlchemy ORM
│   │   ├── schemas/     # Pydantic request/response + LLM output schemas
│   │   ├── routers/     # auth, subjects, documents, topics, schedule, sessions, videos
│   │   ├── services/    # parsing, pyq_mapping, scheduler/, youtube, streaks
│   │   └── llm/         # client.py, prompts.py
│   └── tests/
└── frontend/
    └── src/
        ├── api/         # typed fetch client
        ├── pages/       # Login, Onboarding, Subjects, Upload, Review, Planner, Crash
        ├── components/
        └── styles/
```

---

## 3. Database schema (7 tables + 1 cache)

```
users            id, email, password_hash, name,
                 availability JSONB  -- [{day:0-6, start:"18:00", end:"22:00"}]
                 college_hours JSONB -- same shape; subtracted from availability
                 current_streak, longest_streak, last_completed_date, created_at
subjects         id, user_id→users, name, code, credits, exam_date, created_at
uploaded_documents id, user_id, subject_id, doc_type(syllabus|pyq), filename,
                 storage_path, status(pending|parsing|parsed|failed), error, year, created_at
units            id, subject_id, number, title, order
topics           id, unit_id, title, description, estimated_minutes, difficulty(1-3),
                 pyq_score (derived), is_user_edited, order
pyq_matches      id, topic_id, document_id, question_text, year, marks
study_sessions   id, user_id, topic_id, subject_id, date, start_time, end_time,
                 mode(normal|crash), status(planned|done|missed|skipped),
                 completed_at, rescheduled_from_id, plan_version
video_cache      query_key (PK), results JSONB, fetched_at   -- shared across users
```

Indexes: `study_sessions(user_id, date)`, `topics(unit_id)`, `pyq_matches(topic_id)`.
Cascade deletes from subject → units → topics → matches/sessions.

---

## 4. Phased execution

Each phase ends with a demoable milestone and its own tests.

### Phase 1 — Foundation (≈2–3 days)
1. Scaffold the repo, `docker-compose` with Postgres, `.env` config via `pydantic-settings`.
2. Async engine + session dependency (`core/db.py`); ORM models for all tables.
3. Alembic init + first migration; `alembic upgrade head` works against Docker DB.
4. Auth: `POST /auth/signup`, `POST /auth/login`, `get_current_user` dependency; `GET /me`.
5. CRUD: `/subjects` (incl. credits, exam_date), `PUT /me/availability`.
6. Tests: auth flow, a user can't read another user's subjects.

**Milestone:** sign up, log in, add subjects and availability with curl or Swagger.

### Phase 2 — Upload & AI parsing (≈3–4 days)
1. `POST /subjects/{id}/documents` (multipart): save the file to local `uploads/` (S3 later) and insert a row with status `pending`.
2. Background job: extract text → call the LLM with a strict `SyllabusExtraction` schema
   (`units[{number,title,topics[{title,description,estimated_minutes,difficulty}]}]`) →
   validate → write units and topics in one transaction → status `parsed`. On validation failure, retry once with the error fed back, then mark `failed`.
3. PYQ job: send the PYQ text plus the subject's **existing topic list (with IDs)** and get back
   `matches[{topic_id, question_text, marks}]`. Validate that every `topic_id` exists. Replace the existing matches for that document, then recompute `pyq_score` (e.g. Σ marks weighted toward recent years).
4. `GET /documents/{id}` for status polling. Topic edit endpoints (`PATCH /topics/{id}`, merge, delete) for the review step.
5. Tests: mock `LLMClient` with fixture JSON. Add one opt-in "live" test with a real sample syllabus.

**Milestone:** upload a real syllabus PDF and see the clean unit/topic tree in Swagger.

### Phase 3 — Scheduling engine (≈4–5 days, the core)
`services/scheduler/` is pure Python:

```python
generate_plan(slots: list[Slot], subjects: list[SubjectInput], topics: list[TopicInput],
              mode: Mode, today: date, fixed: list[Session],
              study_until: dict[subject_id, date] | None = None,   # Normal mode deadlines
              coverage_percent: int = 70,                          # Crash mode cutoff
              time_budget_minutes: int | None = None) -> PlanResult  # sessions + warnings + summary
```

**Normal mode**
1. Work out each subject's deadline: the student's `study_until` (global, with an optional per-subject override). If none is given, default to a 4-week window. If the subject has an `exam_date`, the deadline can't go past it, and the last 1–2 days before it are reserved for revision. Validate: not in the past (IST), at most about a year ahead. Build free slots per day from `availability − college_hours`, from today until each deadline.
2. Split slots into blocks (e.g. 45–60 min, with a minimum block size).
3. Budget per subject = total free minutes × credits / Σcredits, capped by the topic minutes that subject actually needs. Redistribute any surplus.
4. Fill day by day with weighted round-robin across subjects. Keep topic order within a unit. Avoid more than N blocks of the same subject per day. Topics longer than a block split across blocks. Stop each subject's topics before its exam date and reserve the last 1–2 days for revision.
5. Report an overflow warning if the needed minutes exceed the available minutes, with numbers ("need 42h, have 30h; move the date to 12 Feb or drop N low-priority topics"). Never silently drop topics in Normal mode.
6. Return an estimated finish date per subject.

**Crash mode**
No deadline. The number of days is an **output**.
1. Rank topics by `pyq_score` (tie-break: difficulty asc, i.e. quick wins first).
2. Accumulate coverage (share of total past-paper marks) down the ranked list and stop at the student's cutoff: `coverage_percent` (default 70) or `time_budget_minutes`. Show a "not covered" list.
3. Pack the chosen topics into free slots from today, highest priority first. Report the total length ("about 3 days").
4. `GET /schedule/crash-preview` returns the ranked topics with running coverage, so the UI slider can show the effect before generating.
5. If a subject has no PYQ data, every score is 0 and the ranking is meaningless. Return a "no priority data" result and ask the student to upload a PYQ (later option: let the LLM rate topic importance from the syllabus).

**Completion, streaks, rescheduling**
- `PATCH /sessions/{id}` → done or skipped. Update the streak using IST dates (`APP_TZ`): the streak increments on the first completion of a day, and a gap resets it.
- Nightly job, or lazily on dashboard load: past `planned` sessions become `missed`.
- `POST /schedule/rebalance` regenerates future sessions for remaining topics, keeping done ones fixed, and bumps `plan_version`.
- Endpoints: `POST /schedule/generate?mode=`, `GET /schedule?from=&to=`, `GET /schedule/today`.
- Tests: heavy unit tests on the pure scheduler (credit proportionality, no clash with college hours, deadline too tight, deadline past the exam date, default 4-week window, overflow, crash ordering and coverage cutoff, no-PYQ case, rebalance idempotency).

**Milestone:** generate a week plan from parsed topics, mark sessions done, see the streak move.

### Phase 4 — YouTube integration (≈1–2 days)
1. `services/youtube.py`: query = `"{subject} {topic} lecture"` (normalized lowercase into `query_key`). Use `search.list` with `type=video`, `videoDuration=medium`, `relevanceLanguage=en`, max 5 results.
2. Check `video_cache` first (TTL around 30 days) and fetch only on a miss.
3. `GET /topics/{id}/videos` is called lazily by the Crash view. Handle quota errors gracefully: show a "search on YouTube" link as the fallback.

**Milestone:** the Crash topic list returns video links, and a second call doesn't hit the API.

### Phase 5 — React frontend (≈5–7 days)
1. Auth pages + token storage + protected routes.
2. Onboarding wizard: weekly availability grid (click/drag blocks), college hours, subjects + credits + exam dates.
3. Upload page: drag-and-drop per subject and per type, with live status chips (polling).
4. **Review page:** editable unit/topic tree with minutes and difficulty.
5. Planner dashboard: today plus a week view, Normal/Crash toggle, one-click completion, streak counter, "rebalance" button, and an overflow warning banner.
6. Crash view: ranked topic list with PYQ badges (years and marks) and expandable video links.

**Milestone:** the full flow end to end in the browser.

### Phase 6 — Hardening (ongoing)
Upload size and type limits, rate limiting on LLM endpoints, per-user LLM cost cap, structured
logging, error states in the UI, deploy (Render/Fly/Railway + managed Postgres, frontend on Vercel/Netlify).

---

## 5. Key risks & mitigations

| Risk | Mitigation |
|------|------------|
| Bad LLM extraction | Pydantic validation with a retry, plus a human review step and editable topics |
| Scanned PDFs | Native PDF input to the LLM |
| YouTube quota | Shared cache, lazy fetch, fallback search link |
| Scheduler edge cases (no free time, exam tomorrow, 0 topics) | Pure-function tests, explicit overflow reporting |
| Crash mode on a subject with no PYQ data | Detect all-zero scores, show "no priority data", prompt for a PYQ upload |
| Student doesn't know the exam date | Optional `exam_date`; `study_until` or a 4-week default drives Normal mode |
| LLM cost | Parse once per document, cache by file hash, and skip re-parsing identical uploads |

## 6. Out of scope for MVP
Google Calendar sync, notifications, mobile app, shared/community syllabi, spaced repetition.
These are good v2 candidates. A shared syllabus library per university plus course code would cut LLM cost a lot.

## 7. Suggested first steps
1. `docker-compose.yml` + backend scaffold + config
2. Models + first Alembic migration
3. Auth + subjects CRUD with tests
