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
├── frontend/          # Next.js application
├── backend/           # FastAPI application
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

The Docker database is available on `127.0.0.1:5433` with:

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

## Phase 1 frontend

Install dependencies and run the development server from `frontend/`:

```powershell
cd frontend
pnpm install --frozen-lockfile
Copy-Item .env.example .env.local
pnpm dev
```

The frontend runs at `http://localhost:3000` and expects the FastAPI backend at
`http://localhost:8000`.

Run the frontend type check, production build, and Playwright tests:

```powershell
pnpm exec tsc --noEmit
pnpm build
pnpm test:e2e
```

## Production deployment: Vercel multi-service project

The root [vercel.json](./vercel.json) configures two services in one Vercel
project: `frontend` handles `/` and all non-API paths, while `backend` handles
`/api/*`. The backend is publicly reachable only through the `/api/*` rewrite.
The browser calls the same-origin `/api` path, so no service binding is needed:
there are no server-to-server calls between the frontend and backend. Keep the
backend endpoints protected by their existing authentication and authorization.

1. In Vercel, import this repository and select the `main` branch.
2. Set the Vercel project Root Directory to the repository root (`.`), not
   `frontend`; Vercel must read the root `vercel.json`.
3. Configure the backend service environment with `DATABASE_URL` (the Neon
   pooled connection string), a unique high-entropy `SECRET_KEY`, and
   `APP_ENV=production`. Keep database credentials and secrets out of the
   frontend service and Git. The backend accepts Neon URLs and adapts them for
   its `asyncpg` driver.
4. Do not set `NEXT_PUBLIC_API_URL` in Vercel. Remove any existing value that
   points to Render. With this unset, browser API requests use the Vercel
   deployment's origin and the `/api/*` rewrite routes them to FastAPI.
5. Deploy and check the frontend URL. Verify API routing by requesting
   `/api/auth/me` without credentials (expect `401` or `403`), then test
   sign-in and an authorized API request.
6. Configure separate Production and Preview database environment values if
   both environments are enabled. Do not point a public deployment at demo
   accounts whose credentials are shared in the sample seed script.

The existing Neon branches already have migrations applied; do not run
migrations during Vercel's build. Vercel filesystem storage is ephemeral, so do
not upload real or confidential documents. The R2 values in
`backend/.env.example` are placeholders and do not enable durable storage.

## Alternative production deployment: separate Vercel + Render

UMURAGE is still a prototype. Hosting it does not mean that its workflows,
permissions, departments, or content have been confirmed as official RRA
policy. Review the security and operational assumptions before making it
available to real users or taxpayer data.

### Important: document storage

The backend currently writes case documents, signed opinion artifacts, and
legal-library files to the local filesystem. Render and Vercel use ephemeral
disks by default; local uploads can disappear during restarts or redeploys and
are not shared with the frontend. Do not enable production uploads on this
storage configuration. Cloudflare R2 or AWS S3 must be backed by an implemented
and tested storage adapter before production uploads are enabled.

R2-related variables are listed in `backend/.env.example` as planning
placeholders only. The current application does not read them or store files in
R2. Configuring those variables alone does not make uploads durable.

### 1. Prepare PostgreSQL

1. Create a managed PostgreSQL database with your chosen provider (for example,
   Neon).
2. For Neon local development, link the project and run `neon deploy`; the CLI
   stores pooled `DATABASE_URL` and direct `DATABASE_URL_UNPOOLED` in the
   repository-root `.env.local`. That file is Git-ignored and the backend reads
   it automatically. The backend adapts Neon URLs for its existing asyncpg
   driver; app traffic uses the pooled URL, while Alembic uses the direct URL.
3. Keep both connection strings private. In Render, set `DATABASE_URL` to the
   pooled URL and `DATABASE_URL_UNPOOLED` to the direct URL; never put either in
   source control.

### 2. Deploy the backend to Render

1. Push this repository to a Git provider connected to Render.
2. In Render, choose **New +** → **Web Service**, then connect the repository.
3. Choose **Docker** as the runtime. Set **Root Directory** to `backend` so
   Render uses `backend/Dockerfile`.
4. Choose an appropriate production instance and region, then create the
   service.
5. In the service's **Environment** settings, add:
   - `DATABASE_URL`: the managed database connection string using
     `postgresql+asyncpg://`.
   - `SECRET_KEY`: a newly generated, high-entropy secret. Never use the sample
     value from `.env.example`.
   - `ALLOWED_ORIGINS`: `http://localhost:3000,http://127.0.0.1:3000` while
     configuring, then include the exact Vercel production origin, for example
     `http://localhost:3000,http://127.0.0.1:3000,https://your-project.vercel.app`.
     Comma-separate origins; do not include paths or a trailing slash.
   - `APP_ENV`: `production`.
   - `CASE_UPLOAD_DIR`: a writable path such as `private_uploads` (temporary
     only; do not rely on it for durable production uploads).
6. Save changes and deploy. Render supplies `PORT`; the container binds Uvicorn
   to it. Set the service's health-check path to `/health` if that setting is
   available.
7. After deployment, copy the public service URL (for example,
   `https://umurage-api.onrender.com`) and verify its `/health` endpoint returns
   `{"status":"ok"}`.
8. Apply database migrations before using the app. In the Render service's
   **Shell**, run `alembic upgrade head` from the backend working directory if
   the service image exposes the shell. Otherwise configure a pre-deploy
   command to run `alembic upgrade head`. Confirm the migration completed
   successfully in the deploy logs.

### 3. Deploy the frontend to Vercel

1. In Vercel, choose **Add New…** → **Project**, import the same repository,
   and select **frontend** as the **Root Directory**.
2. Confirm the detected framework is **Next.js** and the package manager is
   `pnpm`; keep the default build command unless your project settings require
   `pnpm build`.
3. In **Environment Variables**, add `NEXT_PUBLIC_API_URL` with the public
   Render backend URL, without a trailing slash (for example,
   `https://umurage-api.onrender.com`).
4. Select the production environment and any preview environments you intend
   to use, then deploy.
5. Copy the production Vercel origin (such as
   `https://your-project.vercel.app`) and add it to the Render service's
   `ALLOWED_ORIGINS`, preserving the localhost origins only if still needed.
   Save and redeploy/restart the Render service for the new CORS value to take
   effect.
6. Open the Vercel deployment, sign in, and verify frontend requests reach the
   Render API. Check the browser console and Render logs for CORS or startup
   errors.

Never paste production secrets into Git, the frontend environment, or client-
side `NEXT_PUBLIC_*` variables. Any `NEXT_PUBLIC_*` value is exposed to browser
code.
