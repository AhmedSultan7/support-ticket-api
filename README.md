# Support Ticket API

A small REST API for support tickets, built as the first milestone of a DevOps
portfolio project. You can **create a ticket**, **save it in PostgreSQL**, and
**read it back after restarting the API** (or the database).

Stack: Python 3.12 · FastAPI · PostgreSQL 17 · SQLAlchemy 2 (synchronous) ·
Psycopg 3 · Alembic · Pydantic Settings · pytest.

> **Local learning project.** There is no authentication. Do not expose it to a
> network or put real data in it. See [Security notes](#security-notes).

## What the application does

| Method & path        | What it does                                                      |
| -------------------- | ----------------------------------------------------------------- |
| `POST /tickets`      | Create a ticket (`title`, `description`). Status starts `open`.   |
| `GET /tickets/{id}`  | Get one ticket, or `404` with `{"detail": "Ticket not found"}`.   |
| `GET /tickets`       | List tickets, newest first. Supports `limit` (1-100, default 20) and `offset` (default 0). |
| `GET /health/live`   | "Is the process running?" Never touches the database.             |
| `GET /health/ready`  | "Can it reach PostgreSQL?" `200` if yes, `503` if not.            |
| `GET /docs`          | Interactive API documentation (Swagger UI).                       |

Rules for a ticket:

- `title`: 1-150 characters after trimming surrounding whitespace.
- `description`: 1-5000 characters after trimming surrounding whitespace.
- `status`: `open` or `resolved`. New tickets are always `open`; clients cannot set it.
- `created_at`: set by the database, returned in UTC (e.g. `2026-01-01T12:00:00Z`).
- Unknown fields (including `id`, `status`, `created_at`) are rejected with `422`.

The same length/blank rules are enforced twice: by the API (friendly `422`
errors) and by PostgreSQL `CHECK` constraints (so bad data can't get in any other way).

## Intentionally out of scope (for this milestone)

Authentication or users, a frontend, update/delete endpoints, an application
Dockerfile, async database code, Redis/queues, and any cloud or orchestration
tooling (AWS, Terraform, Ansible, Kubernetes, Helm, Jenkins). These come in later
milestones.

## Prerequisites

- Python 3.12 (`python3.12 --version`)
- Docker with Docker Compose v2 (`docker compose version`)
- `curl`

## Setup from a fresh checkout

Run every command from the project's root folder (the one containing `compose.yaml`).

### 1. Create and activate a virtual environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```bash
pip install -r requirements-dev.txt
```

(`requirements.txt` has only what the API needs to run; `requirements-dev.txt`
adds the testing tools. Both pin exact versions.)

### 3. Create your `.env` file

```bash
cp .env.example .env
```

`.env` is ignored by git. The defaults work as-is for local development.

### 4. Start PostgreSQL and check that it is healthy

```bash
docker compose up -d --wait postgres
docker compose ps
```

`--wait` returns once the container's health check passes. `docker compose ps`
should show `postgres` as `healthy`. You can also ask PostgreSQL directly:

```bash
docker compose exec postgres pg_isready -U ticket_user -d tickets_dev
```

### 5. Apply the database migrations

```bash
alembic upgrade head
alembic current          # should print: 0001 (head)
```

Useful extras:

```bash
alembic history                      # list migrations
docker compose exec postgres psql -U ticket_user -d tickets_dev -c '\d tickets'   # inspect the table
alembic downgrade -1                 # undo the last migration (DELETES the tickets table and its data)
alembic upgrade head                 # re-apply
```

### 6. Start the API

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Add `--reload` while editing code. Stop it with `Ctrl+C`.

### 7. Open the documentation

Visit <http://127.0.0.1:8000/docs>. You can try every endpoint from the browser.

## Try it with curl

Open a second terminal (the API keeps running in the first).

**Create a ticket**

```bash
curl -i -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{"title": "Cannot access dashboard", "description": "The dashboard returns an error after signing in."}'
```

Expected: `HTTP/1.1 201 Created` and a body like

```json
{"id":1,"title":"Cannot access dashboard","description":"The dashboard returns an error after signing in.","status":"open","created_at":"2026-01-01T12:00:00.123456Z"}
```

**Retrieve that ticket** (use the `id` from the response)

```bash
curl -i http://127.0.0.1:8000/tickets/1
```

**List tickets** (newest first)

```bash
curl http://127.0.0.1:8000/tickets
curl "http://127.0.0.1:8000/tickets?limit=5&offset=0"
```

**Health checks**

```bash
curl -i http://127.0.0.1:8000/health/live    # {"status":"ok"}
curl -i http://127.0.0.1:8000/health/ready   # {"status":"ready"} or 503 {"status":"not_ready"}
```

**See a validation error**

```bash
curl -i -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{"title": "   ", "description": "x", "status": "resolved"}'
# HTTP/1.1 422 - blank title, and "status" is not allowed
```

## Manual persistence demonstration

This proves tickets survive restarts. Use the two terminals from above.

1. **Create a ticket**
   ```bash
   curl -X POST http://127.0.0.1:8000/tickets \
     -H "Content-Type: application/json" \
     -d '{"title": "Persistence demo", "description": "Will I still exist after restarts?"}'
   ```
2. **Record its ID** from the response (the examples below assume `1`; use yours).
3. **Stop and restart the API:** press `Ctrl+C` in the API terminal, then run
   `uvicorn app.main:app --host 127.0.0.1 --port 8000` again.
4. **Retrieve the same ticket:**
   ```bash
   curl http://127.0.0.1:8000/tickets/1
   ```
5. **Restart PostgreSQL without deleting the volume:**
   ```bash
   docker compose restart postgres
   docker compose up -d --wait postgres      # waits until it is healthy again
   ```
6. **Retrieve the same ticket again:**
   ```bash
   curl http://127.0.0.1:8000/tickets/1
   ```
   The API reconnects by itself; the ticket is still there.

## Running the tests safely

The tests use a **real PostgreSQL** database, separate from your development one:

- Service `postgres-test` in `compose.yaml`: different user, password, database
  name (`tickets_test`) and port (`5433`), and **no volume** (its data lives in
  memory and vanishes when the container is removed).
- `TEST_DATABASE_URL` in `.env` points at it.

```bash
docker compose up -d --wait postgres-test
python -m pytest
```

Safety guards (in `tests/conftest.py`):

- Database tests **refuse to run** unless `TEST_DATABASE_URL` is set.
- The test database name **must end with `_test`**.
- The tests **refuse to run** if `TEST_DATABASE_URL` points at the same
  host/port/database as your development `DATABASE_URL`.
- The only destructive statement (`TRUNCATE`, to give each test an empty table)
  runs through the vetted test connection. The development database is never
  dropped, truncated or reset.
- Tests apply the real Alembic migrations to the test database (no
  `create_all` shortcut), and don't depend on running order.

When finished: `docker compose stop postgres-test`, or remove it completely with
`docker compose rm -sf postgres-test`.

## Stopping PostgreSQL without deleting data

```bash
docker compose stop        # stops containers; start again with: docker compose up -d --wait postgres
# or
docker compose down        # removes containers and the network, KEEPS the data volume
```

Both keep your tickets. (Never add `-v` unless you mean to wipe the data.)

### Destructive: delete the local development database

> **WARNING: this permanently deletes all development data.** There is no undo.
> Tickets in the development database will be gone.

```bash
docker compose down -v
```

`-v` also removes the named volume `postgres_dev_data`. Afterwards run
`docker compose up -d --wait postgres` and `alembic upgrade head` to start fresh.
If you also started the test database, use `docker compose --profile test down -v`.

## Why things are set up this way

**Why the API runs locally while PostgreSQL runs in Docker.** A database is
awkward to install by hand, and Docker gives everyone the same PostgreSQL 17
with one command. The API, on the other hand, is the code you are actively
editing, so running it directly in a virtualenv gives the fastest feedback loop
(auto-reload, simple debugging). Packaging the API in its own Docker image is a
planned later step.

**Why migrations are separate from application startup.** Schema changes are
deliberate, reviewable steps recorded in Git (`alembic/versions/`), not a side
effect of starting a server. If every API instance changed the schema on boot,
several instances could collide, the app would need powerful database
permissions at all times, and a mistake could change a database unnoticed.
Running `alembic upgrade head` explicitly also lets you roll back with
`alembic downgrade`.

**How the named volume preserves data.** PostgreSQL stores its files in
`/var/lib/postgresql/data` inside the container. `compose.yaml` mounts a Docker
*named volume* (`postgres_dev_data`) there. Containers are disposable, but the
volume lives separately: you can stop, restart or even remove and recreate the
container and the data remains. Only `docker compose down -v` (or
`docker volume rm`) deletes it.

**Why the development credentials are not production credentials.** The
password in `.env.example` is public (it is in the repository), simple, and the
same for everyone who clones the project. It is only safe because the database
listens on `127.0.0.1` (your machine only) and holds throwaway data. A real
environment needs unique, strong secrets stored in a secrets manager, never in Git.

## Security notes

- **There is no authentication.** Anyone who can reach the API can create and
  read every ticket. That is why the README starts uvicorn on `127.0.0.1`
  (this machine only). It is for local learning only.
- PostgreSQL ports are bound to `127.0.0.1` only.
- `.env` is git-ignored; only `.env.example` (with clearly labeled fake local
  values) is committed.
- Health responses never include credentials, connection strings or stack traces.

## Troubleshooting

**PostgreSQL is not ready**
- `docker compose ps` should show `healthy`. If it says `starting`, wait a few seconds.
- Look at the logs: `docker compose logs postgres`.
- `curl http://127.0.0.1:8000/health/ready` returning `503` means the API cannot
  reach the database: is the container running, and does the port in
  `DATABASE_URL` match `POSTGRES_PORT`?

**Port conflicts** (`port is already allocated` / `address already in use`)
- Something else uses port 5432 (often a PostgreSQL installed on your computer),
  or 8000 for the API. Find it: `lsof -i :5432` (macOS/Linux) or
  `netstat -ano | findstr 5432` (Windows).
- Easiest fix: change the port. In `.env` set e.g. `POSTGRES_PORT=5434` **and**
  use the same port in `DATABASE_URL`, then `docker compose up -d --wait postgres`.
  For the API use `uvicorn ... --port 8001`. The test database port is
  `TEST_POSTGRES_PORT` plus `TEST_DATABASE_URL`.

**Incorrect credentials** (`password authentication failed for user ...`)
- Make sure `DATABASE_URL` matches `POSTGRES_USER`, `POSTGRES_PASSWORD`,
  `POSTGRES_DB` and the port in `.env`.
- Important: PostgreSQL only reads `POSTGRES_PASSWORD` the **first** time it
  creates the volume. If you change the password in `.env` later, the database
  keeps the old one. Either put the old password back, or (if the data is
  disposable) delete the volume with the destructive command above.

**Missing migrations** (`relation "tickets" does not exist`)
- Run `alembic upgrade head`, then `alembic current` (should say `0001 (head)`).
- Note `/health/ready` only runs `SELECT 1`, so it can say `ready` even when
  the table has not been created yet.

**Missing environment variables**
- `Field required ... database_url` on startup, or the tests saying
  `TEST_DATABASE_URL is not set`: you have not created `.env`. Run
  `cp .env.example .env`. (The app finds `.env` in the project root regardless of
  which folder you run from. Real environment variables override `.env`.)
- `DATABASE_URL must start with 'postgresql+psycopg://'`: the URL must use the
  Psycopg 3 driver prefix exactly as shown in `.env.example`.

## How a request flows

```
HTTP request
  -> FastAPI routes it (app/routes/tickets.py)
  -> Pydantic validates the input (app/schemas.py)        invalid -> 422, stop
  -> get_db opens ONE database session for this request   (app/database.py)
  -> SQLAlchemy sends SQL to PostgreSQL (app/models.py)
       (CHECK constraints are the last line of defense; the DB fills in id,
        status and created_at)
  -> the result is converted to the response schema (UTC timestamp)
  -> the session is closed, even on errors
  -> HTTP response
```

## Project layout

```
app/
  main.py            FastAPI app; checks settings at startup; registers routers
  config.py          Settings (DATABASE_URL, connect timeout) from env / .env
  database.py        Engine, session factory, get_db (one session per request)
  models.py          SQLAlchemy table definition (Ticket)
  schemas.py         Pydantic request/response shapes and validation
  routes/tickets.py  Create / get / list endpoints
  routes/health.py   Liveness and readiness endpoints
alembic/             Migrations (env.py reads the URL from settings; versions/0001_...)
alembic.ini          Alembic settings (no credentials)
tests/               conftest.py (guards + fixtures), ticket, health, DB-constraint tests
compose.yaml         PostgreSQL dev service + isolated test service
.env.example         Example local-only configuration
requirements*.txt    Pinned dependencies
```
