# UMURAGE

UMURAGE is a prototype internal legal case management and legal intelligence platform for the Rwanda Revenue Authority (RRA) Law Department.

> This repository is a prototype and does not represent an officially deployed RRA system or confirmed RRA policy.

## Repository structure

```text
UMURAGE/
├── .github/
│   ├── copilot-instructions.md
│   └── prompts/
│       └── umurage-master.prompt.md
├── frontend/          # Next.js application (later phase)
├── backend/           # FastAPI application (later phase)
├── infrastructure/    # Deployment configuration
├── docs/
│   └── assumptions.md
└── docker-compose.yml
```

## Phase 0 prerequisites

- Docker Desktop or Docker Engine with Docker Compose
- Git

## Start local PostgreSQL

From the repository root:

```powershell
docker compose up -d
docker compose ps
```

The database is available on `localhost:5432` with:

- Database: `umurage`
- Username: `umurage`
- Password: `umurage_dev_password`

Stop the database:

```powershell
docker compose down
```

Remove the database volume for a clean reset:

```powershell
docker compose down -v
```

## Development rules

Read [.github/copilot-instructions.md](.github/copilot-instructions.md) and [.github/prompts/umurage-master.prompt.md](.github/prompts/umurage-master.prompt.md) before development.

Do not add business logic until each approved phase begins.

## Phase 1 backend

Create the backend environment:

```powershell
cd backend
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[test]"
Copy-Item .env.example .env
```

Start PostgreSQL from the repository root:

```powershell
docker compose up -d
```

Apply migrations and seed fictional Phase 1 users:

```powershell
cd backend
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m app.seeds.phase1
```

Run tests:

```powershell
.venv\Scripts\python.exe -m pytest -q
```
