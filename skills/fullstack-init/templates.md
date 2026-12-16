# Fullstack Templates

## Layout

```
<project>/
├── AGENTS.md                 # rules/agents-md.md; records auth, rate-limit, and probe wiring
├── Makefile
├── docker-compose.yml        # db + migrate + app (local only)
├── Dockerfile                # 3 stages: frontend-build -> backend-build -> runtime
├── db_migrate.py             # copied from plugin (§2)
├── db/migrations/            # <YYYYMMDDHHMMSS>_<description>.sql (dbmate format)
├── run.sh                    # rules/python.md; entrypoint = python -m <pkg>
├── pyproject.toml            # + committed uv.lock
├── .env.example .gitignore .pre-commit-config.yaml .secrets.baseline
├── specs/README.md
├── docs/ARCHITECTURE.md
├── src/<pkg>/                # __main__.py, main.py, config.py, db.py, models.py, schemas.py, routers/
├── tests/                    # conftest.py, test_api.py, test_e2e.py
└── frontend/                 # vite + react + ts (omit if no UI)
```

## Dockerfile runtime stage

Stages 1 & 2 come verbatim from `rules/react.md` (Packaging, omit if no UI) and `rules/dockerfile.md` (src/ layout). Stage 3:

```dockerfile
FROM python:3.14-slim-trixie
# ARGs + OCI LABELs + ENV re-export of VERSION/COMMIT_HASH/... per rules/dockerfile.md, verbatim.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY --from=backend-build /app/.venv .venv
COPY --from=frontend-build /src/dist /app/static   # omit if no UI (with its stage)
COPY src ./src
COPY db_migrate.py pyproject.toml run.sh ./
COPY db/ ./db/
# Security: non-root; chown before USER so writes under /app work.
RUN useradd -r -s /usr/sbin/nologin -d /app app && \
    chmod +x /app/run.sh /app/db_migrate.py && \
    chown -R app:app /app
USER app
EXPOSE 8000
# Never add trailing comments on exec-form CMD (Docker silently switches to shell-form).
CMD ["./run.sh"]
```

## docker-compose.yml & db/init/01-roles.sql

Two roles, one `DATABASE_URL` variable per `rules/postgres.md` ("Two roles, not one"):

```yaml
services:
  db:
    image: postgres:18-alpine
    # POSTGRES_USER/DB=<pkg> is load-bearing: 01-roles.sql and both URLs reference it.
    environment:
      POSTGRES_USER: <pkg>
      POSTGRES_PASSWORD: <pkg>
      POSTGRES_DB: <pkg>
    # 127.0.0.1: prevents exposing dev Postgres on LAN.
    ports: ["127.0.0.1:${DB_PORT:-5432}:5432"]
    volumes:
      - ./db/init:/docker-entrypoint-initdb.d:ro
      - pgdata:/var/lib/postgresql/data
    # Check the last role 01-roles.sql creates, not pg_isready (bootstrap server answers early).
    healthcheck:
      test: ["CMD-SHELL", "psql -U <pkg> -d <pkg> -tAc \"SELECT 1 FROM pg_roles WHERE rolname='app'\" | grep -q 1"]
      interval: 2s
      timeout: 2s
      retries: 15
      start_period: 10s

  migrate:
    build: .
    command: ["./db_migrate.py"]
    environment:
      DATABASE_URL: postgresql+asyncpg://migrator:migrator@db:5432/<pkg>
    depends_on:
      db: {condition: service_healthy}

  app:
    build: .
    ports: ["127.0.0.1:8000:8000"]
    environment:
      DATABASE_URL: postgresql+asyncpg://app:app@db:5432/<pkg>
    depends_on:
      migrate: {condition: service_completed_successfully}

volumes:
  pgdata:
```

```sql
-- db/init/01-roles.sql (local compose shape only; never grant IN ROLE <owner> in deployed envs)
CREATE ROLE migrator LOGIN PASSWORD 'migrator' IN ROLE <pkg>;
CREATE ROLE app      LOGIN PASSWORD 'app'      IN ROLE <pkg>;
```

## Makefile header

```makefile
.PHONY: install dev test test-e2e coverage lint up down docker-build clean

SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
.ONESHELL:

E2E_PORT ?= 8099
DB_PORT  ?= 5432
MIGRATE_URL := postgresql+asyncpg://migrator:migrator@localhost:$(DB_PORT)/<pkg>
DB_URL      := postgresql+asyncpg://app:app@localhost:$(DB_PORT)/<pkg>
```
