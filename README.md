# Support Ticket API

A small REST API for creating and retrieving support tickets. I built it as a hands-on project to practise the tools and workflows used in DevOps: containers, CI/CD, and Kubernetes deployment with Helm.

The API is built with FastAPI and stores tickets in PostgreSQL. You can run it locally with a Python virtual environment, run the API and database together with Docker Compose, or deploy it to Kubernetes with the Helm chart.

## Tech stack

- Python 3.12 and FastAPI
- PostgreSQL 17
- SQLAlchemy and Psycopg 3
- Alembic for database migrations
- pytest for tests
- Docker and Docker Compose
- Jenkins (multibranch pipeline) for CI/CD
- Docker Hub as the container registry
- Kubernetes (tested on kind) and Helm

## What it does

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/tickets` | Create a ticket |
| GET | `/tickets/{id}` | Get a ticket by ID |
| GET | `/tickets` | List tickets |
| GET | `/health/live` | Check that the API is running |
| GET | `/health/ready` | Check that the API can reach PostgreSQL |
| GET | `/docs` | Open the interactive API documentation |

Tickets have a title, description, status, and creation timestamp. New tickets are created with `open` status. The API validates incoming data, and PostgreSQL also enforces the ticket field constraints.

## Project layout

```text
app/                 FastAPI application (routes, models, settings)
alembic/             Database migrations
tests/               pytest suite
helm/                Helm chart for Kubernetes
Dockerfile           API image
compose.yaml         Local API, development database, and test database
Jenkinsfile          CI/CD pipeline
```

## Run it with Docker Compose

You need Docker and Docker Compose v2. Run all commands from the repository root.

First, create your local environment file:

```bash
cp .env.example .env
```

If you already have a `.env` file, keep it and add any missing values from `.env.example`. The example credentials are for local development only.

The database addresses differ depending on where the API runs:

- Local Python uses `DATABASE_URL`, pointing to `127.0.0.1:5434`.
- Compose passes `DOCKER_DATABASE_URL`, pointing to `postgres:5432`, into the API container as `DATABASE_URL`.
- Both connect to the same development database.
- Tests use a separate database on host port `5433`.

Build the API image, start PostgreSQL, apply the migrations, and start the API:

```bash
docker compose config --quiet &&
docker compose build api &&
docker compose up -d --wait postgres &&
docker compose run --rm api alembic upgrade head &&
docker compose up -d api
```

Check that the services are running:

```bash
docker compose ps
curl -i http://127.0.0.1:8000/health/ready
```

Expected readiness response: `200 OK` with `{"status":"ready"}`.

Open the API docs at http://127.0.0.1:8000/docs.

## Try an endpoint

Create a ticket:

```bash
curl -i -X POST http://127.0.0.1:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Cannot access dashboard",
    "description": "The dashboard returns an error after signing in."
  }'
```

The response includes the new ticket's ID. Use that ID to retrieve it. The example below assumes the ID is `1`; replace it with the ID returned when you create a ticket:

```bash
curl -i http://127.0.0.1:8000/tickets/1
```

List tickets:

```bash
curl -i "http://127.0.0.1:8000/tickets?limit=5&offset=0"
```

## Run it locally

You need Python 3.12 to run the API outside Docker. PostgreSQL still needs to be running; you can use the Compose PostgreSQL service.

Create and activate a virtual environment, then install the dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Ensure your `.env` file is configured as described above.

Start PostgreSQL and apply the migrations:

```bash
docker compose up -d --wait postgres &&
python -m alembic upgrade head
```

Stop the containerized API first if it is running, because both workflows use port 8000:

```bash
docker compose stop api
```

Start the local API:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Stop it with `Ctrl+C`.

## Run the tests

The tests use a separate PostgreSQL database rather than the development database or SQLite. The test database is configured separately in `.env` and uses temporary storage.

After setting up the virtualenv and installing the development dependencies, start the test database and run the suite:

```bash
source .venv/bin/activate
docker compose --profile test up -d --wait postgres-test
python -m pytest -q
```

The tests require `TEST_DATABASE_URL`, check that the database name ends in `_test`, and reject a connection matching the development database's host, port, and name. Cleanup targets only the test database.

Stop the test database when you're done:

```bash
docker compose stop postgres-test
```

Its temporary data is lost when the test container stops or restarts.

The test suite had **59 passing tests** during the Milestone 2 verification.

## CI/CD with Jenkins

A Jenkins multibranch pipeline (defined in the `Jenkinsfile`) runs on every push to the repository. A GitHub webhook triggers the builds.

On every branch the pipeline:

1. Starts a temporary PostgreSQL container.
2. Runs the test suite against it.
3. Builds the Docker image.

On `main` only, it also pushes the image to Docker Hub as `soltanahmed1960/support-ticket-api`, tagged with the short git SHA and `latest`. The registry credentials are stored in Jenkins, not in the repository.

## Deploy to Kubernetes with Helm

The chart in `helm/` deploys:

- the API as a Deployment and Service, with liveness (`/health/live`) and readiness (`/health/ready`) probes
- an optional PostgreSQL 17 StatefulSet with a persistent volume
- a Secret holding `DATABASE_URL`, or a reference to an existing Secret
- a migration Job that runs `alembic upgrade head` after every install and upgrade

I tested it on a local kind cluster, including install, upgrade, and rollback:

```bash
kind create cluster --name tickets
helm upgrade --install tickets ./helm --set postgres.auth.password=<password>
kubectl get pods
kubectl port-forward svc/tickets-support-ticket-api 9000:80
curl http://127.0.0.1:9000/health/ready
```

Open http://127.0.0.1:9000/docs to try the API. Use any free local port; Jenkins and local development often occupy 8000 and 8080.

Useful chart options:

| Value | Purpose |
| --- | --- |
| `image.tag` | Image tag to deploy (use a git SHA for real deployments) |
| `replicaCount` | Number of API replicas |
| `postgres.enabled` | Set to `false` to use an external database |
| `database.existingSecret` | Name of a Secret with a `DATABASE_URL` key, so no password is stored in Helm values |
| `database.url` | Database URL when `postgres.enabled=false` and no existing Secret is used |

The application requires `DATABASE_URL` to start with `postgresql+psycopg://`; the chart builds it that way by default.

Remove the release and its database volume when you are finished:

```bash
helm uninstall tickets
kubectl delete pvc data-tickets-support-ticket-api-postgres-0
```

## A few implementation details

- Database tables are managed with Alembic migrations; the API does not create them automatically at startup.
- The development database stores its data in a named Docker volume, so its data survives container restarts.
- The test database is separate and uses temporary storage.
- The API container runs as a non-root user.
- The liveness endpoint does not depend on PostgreSQL. The readiness endpoint checks the database connection.

During Milestone 2 verification, a ticket survived API and PostgreSQL container restarts. When PostgreSQL was stopped, readiness returned `503` while liveness remained `200`. Readiness and ticket retrieval recovered after PostgreSQL started again, without restarting the API.

> **Data warning:** Do not use `docker compose down -v` unless you intend to delete the development database volume and all its tickets.

## Current scope

This is a learning project, not a production-ready support system. It does not include authentication, a frontend, or ticket update and delete endpoints. Monitoring, GitOps deployment with Argo CD, and infrastructure as code with Terraform and Ansible are planned next steps.

The API and PostgreSQL ports are bound to localhost in the Compose setup. Do not expose this version publicly or use it to store real customer information. Keep your actual `.env` file out of Git.
