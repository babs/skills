---
name: python-init
description: Scaffold or align a plain Python FastAPI service with no database or UI ("new Python project", "bootstrap FastAPI", "init a Python service"). Use fullstack-init if PostgreSQL or React UI is needed.
allowed-tools: Bash, Write, Edit, Read, Glob, Grep
version: "1.4.1"
---

## Context

> Every version pin is a floor, not a ceiling. Check current releases and never downgrade a project.

Follow `${CLAUDE_PLUGIN_ROOT}/rules/python.md`, `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md`, `${CLAUDE_PLUGIN_ROOT}/rules/bash.md`, and `${CLAUDE_PLUGIN_ROOT}/rules/agents-md.md`. Read [templates.md](templates.md) for file templates when creating files.

## 1. Detect mode

- **New** (no `pyproject.toml` or `*.py`): create all files from [templates.md](templates.md) and rules.
- **Align** (existing): audit each item below, fix config/tooling gaps only, never overwrite application logic.

## 2. Create or align files

- **`pyproject.toml`**: pull canonical `dependencies` and `[dependency-groups] dev` from `${CLAUDE_PLUGIN_ROOT}/rules/python.md` ("Default stack (FastAPI)"), `[tool.mypy]` from `${CLAUDE_PLUGIN_ROOT}/rules/python.md` ("Tooling"), and ruff/pytest config from [templates.md](templates.md) ("pyproject.toml"). Align: match tool sections, add missing dev deps, never remove project deps or migrate `requirements.txt` unless asked.
- **`.pre-commit-config.yaml`, `.gitignore`, `.env.example`, `Makefile`**: from [templates.md](templates.md) (keep `.secrets.baseline` committed; leave `APP_JSON_LOGS` commented). Align: merge missing hooks/entries/targets without dropping project-specific ones.
- **`Dockerfile`**: copy verbatim from `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` ("Python build — flat layout"). Align: verify multi-stage, uv, OCI labels/ARGs, non-root, `PYTHONUNBUFFERED`, `PYTHONDONTWRITEBYTECODE`.
- **`run.sh`**: copy canonical script from `${CLAUDE_PLUGIN_ROOT}/rules/python.md` (OTEL bullet) with `<entrypoint>` = `python main.py`, `chmod +x`, wired as Dockerfile `CMD ["./run.sh"]` and Makefile `run` (assumes single-process uvicorn).
- **`main.py`** (new only, [templates.md](templates.md) ("main.py")): Align checks `/healthz`, `fastapi-structured-logging`, and pydantic-settings without overwriting app code.
- **`tests/`** (new only, [templates.md](templates.md) ("tests/")): Align verifies `tests/conftest.py` (`httpx.ASGITransport`), `/healthz` + error test, and `tests/test_e2e.py` with >= 1 `@pytest.mark.e2e` test (prevents pytest exit 5).
- **`AGENTS.md`**: per `${CLAUDE_PLUGIN_ROOT}/rules/agents-md.md`.

## 3. Run gates & output

```bash
uv sync
detect-secrets scan > .secrets.baseline  # only if missing
pre-commit install && pre-commit run --all-files
chmod +x main.py run.sh                  # if present
make docker-build                        # Docker unavailable -> report skipped by name
```

**New project**: report created files and gate results. **Existing project**: checklist (`[x]` compliant / `[~]` updated / `[ ]` manual attention).
