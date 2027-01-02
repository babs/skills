# TAVIC sweep: reference & conventions

## Anthropic defending-code-reference-harness alignment

Source repo: `https://github.com/anthropics/defending-code-reference-harness` (Apache-2.0; optionally shallow-cloned into `<work>/harness-ref/`).

| Harness skill / stage | How `tavic-sweep` uses it |
|---|---|
| `threat-model` | 8-section `threat-model.md` (System context, Assets, Entry points & trust boundaries, Threats T1..Tn, Deprioritized, Open questions, Provenance, Recommended mitigations). Read by every scanner and verifier before starting. |
| `vuln-scan` | Drives `briefs/scan.md`: line-by-line static reading, per-stack security, data-corruption, and resilience classes, explicit "Do not report" list, `"doubt": true` escalation, structured JSONL output with CVSS 3.1 (for security) or impact severity and call-chain evidence. |
| `triage` (Phases 3a & 4a) + TAVIC | Drives `briefs/verify.md` (Threat-led Adversarial Verification In Code): independent adversarial verifier with zero shared context, default assumption = claim is WRONG, backward reachability trace to first call site, protection stress-test on every path, independent CVSS 3.1 or impact severity derivation. |
| `patch` / reproduction | Out of scope for the static sweep. If requested later, run in an isolated phase (`repro/`, separate disposable containers) with explicit user approval. |

**Deliberate deviation from Anthropic `triage` Phase 3**: upstream defaults to 1 finding per verifier and 3 votes. To keep large sweeps tractable, TAVIC batches 4-8 findings per fresh verifier with 1 vote by default, and requires a **second independent verifier** whenever a `Critical` or `High` candidate is `Refuted` (`sweep_db.py status` flags single-vote refuted Critical/High findings; successive verdicts are concatenated and `Confirmed` vs `Refuted` disagreement moves the finding to `to_recheck`).

## Tiering & batch sizing

- **Small repos (<100 files)**: `uv run ./sweep_db.py init --max-lines 1200 --tier1-cap 3 --cap 10`.
- **Large repos (300-1500 files)**: `uv run ./sweep_db.py init --max-lines 3000 --tier1-cap 12 --cap 20` (Tier 1 = auth/security/API/outbound/CI/build, Tier 2 = core engine + primary modules, Tier 3 = secondary modules/parsers, Tier 4 = UI & scripts). Tiers 2-4 use `1.5x --max-lines` as their line budget per batch.
- `init` requires a clean git checkout at `COMMIT`, skips symlinks/submodules, and fails if tracked non-test/non-skipped files match no tier (update `TIER*_PATTERNS` / `SKIP_RE`, or pass `--allow-unmatched` explicitly).
- Exclude tests (`tests/`, `test/`, `__tests__/`, `e2e/`, `test_*.py`, `*_test.py`, `*_test.go`, `*_tests.rs`, `*.test.*`, `*.spec.*`), generated/lock files, docs, binary assets, and translation catalogues (`strings/*.json`) unless specifically audited as attack surface.

## Running background services & reverse proxy

- **Cross-platform (Linux, macOS, Windows)**: run `uv run ./dashboard.py` and `uv run ./sweep_db.py ingest --follow` in separate terminals or background jobs. `dashboard.py` binds to `127.0.0.1:8770` by default (`SWEEP_DASH_HOST` / `SWEEP_DASH_PORT`; set `SWEEP_DASH_PORT=0` to let the OS pick a free port, printed in the startup JSON line). Verify health at `http://<host>:<port>/healthz`.
- **Host header check**: `dashboard.py` rejects unexpected `Host` headers (HTTP 403) to block DNS rebinding. When exposing behind a reverse proxy, set `SWEEP_DASH_ALLOWED_HOSTS=<hostname>` (comma-separated).
- **Linux `systemd-run --user` (optional)**:
  ```bash
  systemd-run --user --unit=<name>-dash --working-directory="$PWD" -p Restart=on-failure -p MemoryMax=512M -E SWEEP_DASH_HOST=<bind-ip> -E SWEEP_DASH_PORT=<port> -E SWEEP_DASH_ALLOWED_HOSTS=<host> "$(command -v uv)" run ./dashboard.py
  systemd-run --user --unit=<name>-ingest --working-directory="$PWD" -p Restart=always -p RestartSec=2 -p StartLimitIntervalSec=0 -p MemoryMax=512M "$(command -v uv)" run ./sweep_db.py ingest --follow
  # Rollback: systemctl --user stop <name>-dash <name>-ingest
  ```
- **Reverse proxy (optional, primarily local/LAN or VPN)**: if proxying from a containerized Traefik with `host.docker.internal`, bind strictly to the container bridge IP (e.g. `docker0`), never `0.0.0.0` without TLS and access control, and not `127.0.0.1` (causes 502 from inside the container). The dashboard serves unpatched findings and `/export.xlsx` with no built-in auth: keep it restricted to local/LAN/VPN, or enable an auth middleware (`forwardAuth`/`basicAuth`) in `templates/traefik-rule.yaml` if reachable beyond a trusted network.

## Verification status lifecycle

- `pending_verification`: Critical, High, Medium, or `doubt: true` finding waiting for an independent verifier (Fable 5.2+ class preferred, Opus 5.6+ class fallback).
- `unverified`: Low/Info with `doubt: false` (can still be verified if desired).
- `confirmed` / `refuted` / `to_recheck`: set by ingesting `results/Vxxx.jsonl` verdict records (verdicts are only accepted from `V*.jsonl` files; `file` records only from `B*.jsonl`).
- `duplicate`: set manually via `uv run ./sweep_db.py finding <ID> verification=duplicate verifier_verdict="Duplicate of <ID>"`.

## Troubleshooting

- **Rejected JSONL lines**: `uv run ./sweep_db.py status` prints the last 10 `error`/`warn` events. Rejected lines leave the file incomplete; append a corrected JSONL line to the same file (never edit past lines).
- **Interrupted scanner batch**: resume pending/assigned/in-progress files with `uv run ./sweep_db.py dispatch <BATCH> --retry`.
- **Edited lines after ingest**: run `uv run ./resync.py .` then `--fix` to sync line numbers, descriptions, evidence, and remediation without touching verdicts.
- **SQLite locks**: `sweep_db.py` uses WAL + `busy_timeout=5000`; scanners must never touch `sweep.db`, and verifiers must only read via `uv run WORK/sweep_db.py claims <IDs>` (which opens `sweep.db` read-only via `as_uri()`).
