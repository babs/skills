---
name: dockerfile-init
description: Create or align a production multi-stage Dockerfile ("write a Dockerfile", "containerize/dockerize this", "align Dockerfile").
allowed-tools: Bash, Write, Edit, Read, Glob, Grep
version: "1.5.1"
---

## Context

> Every version pin is a floor, not a ceiling. Check current releases and never downgrade a project.

Follow `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` and the matching language rule (`${CLAUDE_PLUGIN_ROOT}/rules/python.md`, `${CLAUDE_PLUGIN_ROOT}/rules/golang.md`, etc.).

## 1. Detect language & mode

Detect from root (`pyproject.toml`/`requirements.txt`/`*.py` -> Python, `go.mod`/`*.go` -> Go, `package.json` -> Node.js, `Cargo.toml` -> Rust). No `Dockerfile` -> create; existing -> audit and align.

## 2. Requirements (all languages)

Multi-stage build (builder + runtime), OCI `ARG`s/`LABEL`s per `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md`, non-root runtime user, minimal files copied, port exposed.

`ARG` defaults exist only for local `docker build`; drop redundant pipeline build-arg blocks if CI auto-injects them (`VERSION` on tags only; `v0.0.0` on branches is expected).

## 3. Language templates & align checklists

- **Python**: copy `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` ("Python build — flat layout") (or src-layout if `[build-system]` exists). **OTel is all-or-nothing**: no OTel deps -> drop `opentelemetry-bootstrap`, drop `COPY run.sh`, use `CMD ["python", "main.py"]`; OTel deps present -> create `run.sh` from `${CLAUDE_PLUGIN_ROOT}/rules/python.md`, `chmod +x`, keep `CMD ["./run.sh"]`. Align: multi-stage, uv, OCI labels, non-root, `PYTHONUNBUFFERED=1`, `PYTHONDONTWRITEBYTECODE=1`, `python:3.14-slim-trixie`.
- **Go**: copy `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` ("Go build"). Set `ARG PKG` (`.` for root `main.go`, `./cmd/<binary>` for multi-binary per `${CLAUDE_PLUGIN_ROOT}/rules/golang.md`). Align: multi-stage, `CGO_ENABLED=0`, ldflags against `main.`, `ENV` re-export, distroless nonroot, OCI labels, Go version matched with `go.mod` and CI.
- **Node.js**: [templates.md](templates.md) ("Node.js"). Align: multi-stage, `npm ci`, non-root, OCI labels.
- **Rust**: [templates.md](templates.md) ("Rust"). Align: multi-stage, dep cache trick, distroless nonroot, OCI labels.

## 4. `.dockerignore` & validate

Copy `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` (".dockerignore") + language row (merge when aligning). Run `docker build -t app:local .` and report results (New: created files + language; Existing: `[x]`/`[~]`/`[ ]` checklist).
