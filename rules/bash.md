---
paths: **/*.sh,**/*.bash
---

# Bash Script Guidelines

- Shebang: `#!/usr/bin/env bash`
- Always `set -euo pipefail`
- Temp files via `mktemp` + cleanup trap: `trap 'rm -f "$tmpfile"' EXIT`; several files / workspace → `mktemp -d` + `trap 'rm -rf "$tmpdir"' EXIT`
- Quote all variables: `"$var"`, `"${array[@]}"`
- Use `[[ ]]` over `[ ]`
- Prefer `$(command)` over backticks
- Use `readonly` for constants
- Functions: use `local` for all variables
- Error handling is part of the script, not an afterthought: anticipate failure points (missing command/file, bad args, failed network call), check them (`if ! cmd; then`), and fail with a clear message to stderr and a non-zero exit
- Silence errors (`cmd || true`, `2>/dev/null`) only when justified — handle the case explicitly and comment why
- Exit codes: 0 success, 1 general error, 2 usage error

## Scripts that change a live system (ops, migrations, cutovers)

The log file alone must let someone rebuild what happened:
- Every line timestamped, UTC ISO 8601 (`date -u +%FT%TZ`)
- Everything tee'd to a persistent log file in a known dir, one file per run: `exec > >(tee -a "$log") 2>&1`
- `set -E` + an `ERR` trap that prints script, line, failing command and exit code; capture `$?` first thing in the handler
  - It also fires inside `$(...)`: recover only when `[[ $BASHPID -eq $$ ]]`
  - `die` ends with `return 1`, not `exit`, or the trap is skipped
- Each mutation logs its target and `old → new` (config key, IP, MAC, name, enabled state)
- End with one line stating the final state reached, read back from the system rather than assumed
- Several scripts in one tool: put this in one sourced `lib.sh`, never copy it into each script
