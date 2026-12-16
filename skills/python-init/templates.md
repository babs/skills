# Python Service Templates

## pyproject.toml (tooling snippets)

Dependencies (`dependencies`, `[dependency-groups] dev`) live in `${CLAUDE_PLUGIN_ROOT}/rules/python.md` ("Default stack (FastAPI)"), and `[tool.mypy]` lives in `${CLAUDE_PLUGIN_ROOT}/rules/python.md` ("Tooling"). Combine with:

```toml
[project]
name = "project-name"
version = "0.1.0"
requires-python = ">=3.14"

[tool.ruff]
line-length = 110
target-version = "py314"

[tool.ruff.lint]
select = ["E", "W", "F", "I", "B", "C4", "UP"]

[tool.ruff.lint.isort]
known-first-party = ["project_name"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
# --strict-markers: typo'd marker errors instead of silently moving e2e into fast layer
addopts = "-v --tb=short --strict-markers"
markers = ["e2e: end-to-end tests requiring external services"]
```

## .pre-commit-config.yaml

```yaml
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.16.0
    hooks:
      - id: ruff
        args: [--fix, --exit-non-zero-on-fix]
      - id: ruff-format

  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v6.0.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
        args: [--allow-multiple-documents]
      - id: check-toml
      - id: detect-private-key
      - id: check-executables-have-shebangs
      - id: check-shebang-scripts-are-executable

  - repo: https://github.com/Yelp/detect-secrets
    rev: v1.5.0
    hooks:
      - id: detect-secrets
        args: [--baseline, .secrets.baseline]

  # mypy in project venv: mirrors-mypy resolves third-party deps to Any.
  - repo: local
    hooks:
      - id: mypy
        name: mypy (project venv)
        entry: uv run mypy
        language: system
        types: [python]
        pass_filenames: false
```

## .gitignore & .env.example

`.gitignore` (`.secrets.baseline` is committed, never ignored):
```
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
dist/
*.egg-info/
.venv/
venv/
.env.local
.mypy_cache/
.ruff_cache/
.pytest_cache/
.coverage
htmlcov/
*.log
```

`.env.example` (leave `APP_JSON_LOGS` commented; empty string fails bool parsing):
```
APP_HOST=0.0.0.0
APP_PORT=8000
APP_LOG_LEVEL=INFO
# APP_JSON_LOGS=true|false
```

## Makefile

```makefile
.PHONY: install run lint test test-e2e coverage docker-build docker-run clean

install:
	uv sync

run:
	uv run ./run.sh

lint:
	pre-commit run --all-files

test:
	uv run pytest -m "not e2e"

test-e2e:
	uv run pytest -m e2e

coverage:
	uv run pytest -m "not e2e" --cov --cov-report=term-missing --cov-fail-under=80

docker-build:
	docker build -t app:local .

docker-run:
	docker run --rm -p 8000:8000 app:local

clean:
	rm -rf __pycache__ .mypy_cache .pytest_cache .ruff_cache .coverage htmlcov
```

## main.py (new projects only)

```python
#!/usr/bin/env python3
import os

import fastapi_structured_logging
import uvicorn
from fastapi import FastAPI
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    json_logs: bool | None = None

    model_config = {"env_prefix": "APP_"}


settings = Settings()
log = fastapi_structured_logging.get_logger()

app = FastAPI(title="Service")
app.add_middleware(fastapi_structured_logging.AccessLogMiddleware)


@app.get("/healthz")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def main() -> None:
    if settings.json_logs is True:
        fastapi_structured_logging.setup_logging(json_logs=True, log_level=settings.log_level)
    elif settings.json_logs is False:
        fastapi_structured_logging.setup_logging(json_logs=False, log_level=settings.log_level)
    else:
        fastapi_structured_logging.setup_logging(log_level=settings.log_level)

    log.info(
        "startup",
        version=os.getenv("VERSION", "v0.0.0"),
        commit_hash=os.getenv("COMMIT_HASH", "00000000-dirty"),
        build_timestamp=os.getenv("BUILD_TIMESTAMP", "1970-01-01T00:00:00+00:00"),
        project_url=os.getenv("PROJECT_URL", "unknown"),
    )

    # AccessLogMiddleware already emits JSON access logs; keep uvicorn's loggers off.
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        log_config=None,
        access_log=False,
    )


if __name__ == "__main__":
    main()
```

## tests/ (new projects only)

`tests/__init__.py` (empty), `tests/conftest.py`:
```python
import pytest
from httpx import ASGITransport, AsyncClient

from main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
```

`tests/test_api.py`:
```python
async def test_healthz(client):
    resp = await client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_unknown_route_returns_404(client):
    resp = await client.get("/does-not-exist")
    assert resp.status_code == 404
```

`tests/test_e2e.py` (must have >= 1 `@pytest.mark.e2e` test so `pytest -m e2e` does not exit 5):
```python
import os

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.e2e


@pytest.fixture
def base_url() -> str:
    url = os.environ.get("APP_E2E_URL")
    if not url:
        pytest.skip("APP_E2E_URL not set")
    return url


async def test_healthz_live(base_url: str) -> None:
    async with AsyncClient(base_url=base_url) as ac:
        assert (await ac.get("/healthz")).status_code == 200
```
