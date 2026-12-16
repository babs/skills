---
name: fullstack-init
description: Scaffold or align a FastAPI + PostgreSQL + React app in one OCI image ("new app with a database", "FastAPI + React", "app with UI and Postgres"). For an API without UI or DB, use python-init instead.
allowed-tools: Bash, Write, Edit, Read, Glob, Grep, AskUserQuestion
version: "2.3.1"
---

## Context

> Every version pin is a floor, not a ceiling. Check current releases and never downgrade a project.

Scaffold or align FastAPI + PostgreSQL (async SQLAlchemy + `babs/db_migrate`) + optional React SPA served by the backend. Requires the full plugin install (`rules/` present). Read and copy reference implementations verbatim from:

- `${CLAUDE_PLUGIN_ROOT}/rules/design.md` (stateless doctrine)
- `${CLAUDE_PLUGIN_ROOT}/rules/python.md` (deps, config/`SecretStr`, logging, `run.sh`, shutdown, `httpx`)
- `${CLAUDE_PLUGIN_ROOT}/rules/postgres.md` (`db.py`, DB-unavailable handler, models, migrations, `test-e2e`, two roles)
- `${CLAUDE_PLUGIN_ROOT}/rules/react.md` (frontend stack, SPA guard + 5 regression tests, vitest floor)
- `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` (OCI labels, `backend-build` src/ layout)
- `${CLAUDE_PLUGIN_ROOT}/rules/agents-md.md` & `${CLAUDE_PLUGIN_ROOT}/rules/bash.md`

Templates for layout, Dockerfile runtime stage, `docker-compose.yml`, `01-roles.sql`, and Makefile header live in [templates.md](templates.md).

## 0. Ask first (if unstated)

1. **Project name** (kebab-case; Python package = snake_case).
2. **React UI needed?** Only for genuine interactivity (live state, complex forms, realtime); a form + table is server-rendered FastAPI HTML (§3b).
3. **Auth & rate limiting (mandatory)**: scaffold ships **no auth** and **no rate limiting**. Get an explicit answer ("no auth, private ingress only" is valid) and record both in `AGENTS.md` and `docs/ARCHITECTURE.md`. Personal data or internet-facing -> stop and design auth before generating routes.

## 1. Mode & 2. Prerequisite

- **New** (no `pyproject.toml`): create all files per [templates.md](templates.md) ("Layout").
- **Align** (existing): audit config, tooling, packaging only; never overwrite app logic.
- **Copy `db_migrate.py` FIRST** (stop if missing; never fetch over network; version pinned in `rules/postgres.md`):
  ```bash
  cp "${CLAUDE_PLUGIN_ROOT:?plugin root}/skills/fullstack-init/db_migrate.py" db_migrate.py && chmod +x db_migrate.py
  ```

## 3. Backend

- **`pyproject.toml`**: floors from `rules/python.md` ("Default stack (FastAPI)") + `"sqlalchemy[asyncio]>=2.0"`, `"asyncpg>=0.30"`; dev group + `"aiosqlite>=0.20"`; hatchling `packages = ["src/<pkg>"]`; ruff/mypy/pytest config from `rules/python.md` + `[[tool.mypy.overrides]]` ignoring missing imports on `"asyncpg.*"`.
- **`config.py`**: `env_prefix="APP_"`, `database_url: SecretStr = Field(validation_alias="DATABASE_URL")` with no default.
- **`db.py`**: verbatim from `rules/postgres.md` (Connection).
- **`main.py`** (order matters): `setup_logging` + `AccessLogMiddleware`, guarded `lifespan` dispose, DB-unavailable handler (all 4 failure modes), `/healthz` (touches nothing), `/readyz` (`SELECT 1`), `/api` routers, and **last** the SPA guard (`rules/react.md`, omit if no UI).
- **`__main__.py`**: `uvicorn.run(..., log_config=None, access_log=False, timeout_graceful_shutdown=25)`.
- **`run.sh`**: from `rules/python.md`, entrypoint `python -m <pkg>`, `chmod +x`.
- **Probes** (record in `AGENTS.md`; keep `/readyz` off public ingress): liveness = `/healthz`, readiness = `/healthz` (deliberately not DB-aware to avoid cascading pod eviction on DB blips), startup = `/readyz`.
- **§3b No UI**: omit `frontend-build` stage + `COPY --from`, every `cd frontend` line, the SPA guard block in `main.py`, and `frontend/`/`static/`. For server-rendered pages add `"jinja2>=3.1"` + `"python-multipart>=0.0.20"`, `templates/`, POST-redirect-GET; keep `/api` JSON.

## 4. Frontend (if UI requested)

Scaffold current versions per `rules/react.md`:
```bash
pnpm create vite@latest frontend --template react-ts
cd frontend && pnpm add @tanstack/react-query react-router-dom lucide-react
pnpm add -D tailwindcss @tailwindcss/postcss postcss autoprefixer vitest @vitest/coverage-v8 \
            jsdom @testing-library/dom @testing-library/react @testing-library/jest-dom @testing-library/user-event
```
- `vite.config.ts`: proxy `/api` -> `http://localhost:8000` + enforced coverage thresholds (`rules/react.md`).
- `package.json`: scripts `dev`, `build` (`tsc -b && vite build`), `lint`, `typecheck`, `test` (`vitest run`), `test:coverage` (`vitest run --coverage`), and `"pnpm": {"onlyBuiltDependencies": ["esbuild"]}`. Add one vitest render test.

## 5. Packaging, compose, Makefile & supporting files

- **Dockerfile, `docker-compose.yml`, `db/init/01-roles.sql`, Makefile header**: copy from [templates.md](templates.md) ("Dockerfile runtime stage"), [templates.md](templates.md) ("docker-compose.yml & db/init/01-roles.sql"), and [templates.md](templates.md) ("Makefile header").
- **Makefile targets** (tab-indented; omit `frontend` commands if no UI): `install` (`uv sync`; `cd frontend && pnpm install`), `dev` (`uv run ./run.sh`), `test` (`uv run pytest -m "not e2e"`; `cd frontend && pnpm test`), `coverage` (`uv run pytest -m "not e2e" --cov --cov-report=term-missing --cov-fail-under=80`; `cd frontend && pnpm test:coverage`), `lint` (`pre-commit run --all-files`; `cd frontend && pnpm lint && pnpm typecheck`), `up`/`down` (`docker compose up --build` / `docker compose down -v`), `docker-build` (`docker build -t <project>:local .`), and `test-e2e` copied verbatim from `rules/postgres.md`. Coverage floors are ratchets (raise when comfortably above, never lower).
- **Supporting files**: `.pre-commit-config.yaml` (`rules/python.md`); `.env.example` (`DATABASE_URL` app creds + `APP_LOG_LEVEL=INFO`, keep `# APP_JSON_LOGS=true|false` commented); `.gitignore` (**never** ignore `.secrets.baseline`); `tests/conftest.py` (`DATABASE_URL` set to `sqlite+aiosqlite:///:memory:` before app import, fixture named `sqlite_engine`, JSONB `@compiles`, `ASGITransport`, `get_session` override); `tests/test_api.py` (`/healthz`, error path, `/readyz`, 5 SPA tests, 4-type DB-unavailable matrix + `IntegrityError` via `pytest.raises`); `tests/test_e2e.py` (drift test, idempotency, 1 HTTP case, skip locally / fail in CI); `README.md` (note if `make test-e2e` runs in CI); `specs/README.md`, `docs/ARCHITECTURE.md`, `AGENTS.md`.

## 6. Run gates & output

```bash
uv sync
cd frontend && pnpm install && cd ..     # omit if no UI
detect-secrets scan > .secrets.baseline  # if missing, then commit it
pre-commit install && pre-commit run --all-files
uv run pytest -m "not e2e"
uv run ./db_migrate.py --version
make docker-build                        # Docker unavailable -> report skipped by name
```

**New project**: report **blockers first** (failed commands, missing files referenced by recipes), then created files, gate results, auth/rate-limit decisions, and start commands. **Existing project**: checklist (`[x]` compliant / `[~]` updated / `[ ]` manual attention).
