---
name: go-init
description: Scaffold or align a Go HTTP service to the production standard ("new Go service", "bootstrap Go app", "init a Go service", "align Go project").
allowed-tools: Bash, Write, Edit, Read, Glob, Grep
version: "1.2.1"
---

## Context

Follow `${CLAUDE_PLUGIN_ROOT}/rules/golang.md`, `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md`, and `${CLAUDE_PLUGIN_ROOT}/rules/agents-md.md`. Templates live in [templates.md](templates.md).

## 1. Mode & layout

- **New** (no `go.mod`): create all files from [templates.md](templates.md) and rules.
- **Align** (existing): audit and fix config/tooling gaps only; never overwrite application logic.
- **Two layout axes** (`${CLAUDE_PLUGIN_ROOT}/rules/golang.md`):
  - Entry point: single binary -> root `main.go` (`PKG := .`); multiple -> `cmd/<binary>/main.go` (`PKG := ./cmd/<binary>`). Never create `cmd/` for one binary.
  - Internal structure: `pkg/<domain>/` only when a domain earns separate testing.

## 2. Create or align files

- **`main.go` & `main_test.go`** (new only, [templates.md](templates.md) ("main.go") and [templates.md](templates.md) ("main_test.go")): Align checks the 5 build vars (`Version`, `CommitHash`, `BuildTimestamp`, `Builder`, `ProjectURL`) in startup log, `zap` + `golang.org/x/term` TTY auto-detection with `LOG_FORMAT` and `ISO8601TimeEncoder` in both modes, `/healthz`, separate metrics server (`METRICS_PORT`, default 9090), HTTP timeouts, graceful shutdown with `srv.Close()` fallback, and `_test.go` presence.
- **`Makefile`, `.golangci.yml`, `.gitignore`**: from [templates.md](templates.md) ("Makefile") and [templates.md](templates.md) (".golangci.yml & .gitignore"). Align: verify `build`/`test`/`lint`, `LDFLAGS` targeting `main.`, `docker-build` forwarding `PKG`, all listed linters, and `.gitignore` entries.
- **`Dockerfile`**: copy verbatim from `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` ("Go build"), keeping `ARG PKG="."`. `main.Builder` comes from `$(go version)` inside the builder stage, never `--build-arg`. Align checks multi-stage, OCI labels/ARGs + `ENV` re-export, `main.` ldflags, `ARG PKG`, distroless nonroot, `CGO_ENABLED=0`.
- **`.dockerignore`**: copy `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` (".dockerignore") + `bin/`.
- **`AGENTS.md`**: per `${CLAUDE_PLUGIN_ROOT}/rules/agents-md.md`.

## 3. Run gates & output

```bash
go mod tidy
go test ./...
make docker-build   # Docker unavailable -> report skipped by name
```

**New project**: report created files and `go test` / `golangci-lint run` / `make docker-build` results. **Existing project**: checklist (`[x]` compliant / `[~]` updated / `[ ]` manual attention).
