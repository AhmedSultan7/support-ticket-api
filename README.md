# Support Ticket API

A simple REST API for creating and managing support tickets. Built with FastAPI and PostgreSQL as the first step in a larger DevOps practice project.

## Tech Stack

- **Python 3.12** – Application
- **FastAPI** – REST API
- **PostgreSQL 17** – Database
- **SQLAlchemy 2** – ORM
- **Alembic** – Database migrations
- **Pydantic** – Data validation and settings
- **Docker Compose** – Local PostgreSQL environment
- **Pytest** – Testing

## Features

- Create support tickets
- Retrieve a ticket by ID
- List tickets with pagination
- Validate incoming data
- Store tickets persistently in PostgreSQL
- Database health and application liveness checks
- Database constraints to prevent invalid data
- Automated tests using a separate PostgreSQL test database

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/tickets` | Create a ticket |
| GET | `/tickets` | List all tickets |
| GET | `/tickets/{id}` | Retrieve a ticket |
| GET | `/health/live` | Application health check |
| GET | `/health/ready` | Database connectivity check |
| GET | `/docs` | Swagger API documentation |

## Getting Started

### Prerequisites

- Python 3.12
- Docker
- Docker Compose v2

### 1. Clone the repository

```bash
git clone <repository-url>
cd <project-directory>
```

### 2. Set up the environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

The default configuration is suitable for local development.

### 4. Start PostgreSQL

```bash
docker compose up -d --wait postgres
```

### 5. Apply database migrations

```bash
alembic upgrade head
```

### 6. Start the API

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The API will be available at:

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

## Running Tests

The test suite uses a separate PostgreSQL database to avoid affecting development data.

```bash
docker compose up -d --wait postgres-test
python -m pytest
```

## Project Structure

```text
app/
├── main.py
├── config.py
├── database.py
├── models.py
├── schemas.py
└── routes/
    ├── tickets.py
    └── health.py

alembic/
├── env.py
└── versions/

tests/
compose.yaml
.env.example
requirements.txt
requirements-dev.txt
```

## Current Scope

This is the first milestone of a larger DevOps project.

The focus so far is building a working API, integrating PostgreSQL, managing database migrations, and writing automated tests.

Future milestones will introduce:

- Dockerizing the application
- CI/CD with Jenkins
- Kubernetes deployment
- Helm charts
- Monitoring and observability

## Security

This project is intended for local development and learning.

- No authentication is implemented.
- Do not expose the API publicly.
- Use proper secrets management and production credentials before deploying to a real environment.
