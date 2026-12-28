---
name: ship-feature
description: Use when implementing an approved spec with the user staying in the loop ("implement the spec", "build feature NNN", "ship it"). For unattended/AFK execution use implement-loop; if pacing is unstated, ask once.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep, Agent, Skill, AskUserQuestion
version: "1.12.0"
---

# Ship a feature

Human-paced quality loop per phase of an approved spec:
`implement -> tests -> run gates -> my-review -> fix per triage -> re-review (if C/H in code) -> [swarm-review] -> tests + coverage -> smart-commit`

## 0. Before coding

1. Read `specs/NNN-*.md` (no spec -> run `spec-feature` first). Refuse if `Status != approved` or Open questions is non-empty.
2. Check ACs: if not numbered, a phase lacks **Covers**, an active AC is uncovered, or an external spec lacks `**AC prefix**`, ask to upgrade the spec or proceed without AC tracking. Upgrade -> once the branch exists, add what is missing, show it, and wait for approval.
3. Read target code, `AGENTS.md`, and applicable rules; match surrounding style.
4. Work on a feature branch (never default branch), one phase at a time; set `Status: in progress` when starting phase 1.

## 1. Implement & 2. Tests

- If the phase has a non-`None` **Data model impact**, ship migration and model together (migration first, e.g. `uv run ./db_migrate.py --create "..."`).
- Smallest standalone change matching the spec (contradiction -> stop, update spec, get re-approved). Comments explain WHY, not WHAT.
- Write tests for every AC (citing `NNN-AC3` or `<prefix>-NNN-AC3` when tracking is on), plus real edge cases and error paths (status + body shape). Follow `${CLAUDE_PLUGIN_ROOT}/rules/testing.md` when present (independent literals, boundary mocks, no test-only prod code, mutation check) and ensure each test fails when the implementation is removed.

## 3. Run gates

Run every gate the project defines (`make test`, `pre-commit run --all-files`, and `make docker-build` / `docker build .` when a `Dockerfile` exists; Docker unavailable -> report skipped by name). State explicitly if no test or lint gate is declared. Judge on raw output, not exit code alone (`skills/smart-commit/SKILL.md` step 4). Auto-fix -> review and re-stage; failure -> fix root cause; broken upstream hook -> stop and ask (never `SKIP=`/`--no-verify` without per-turn permission).

## 4. Review & 5. Fix findings

- Dispatch `my-review` in a fresh agent per `skills/iterative-review/SKILL.md` ("Fresh review").
- Handle every finding per `skills/my-review/SKILL.md` ("Triage") and `skills/my-review/SKILL.md` ("The fix bar"): **Fixed** (Critical/High + Medium/Low `bug`/`security`/`doc-form`, root cause + real edges, for code changes, with a test verified red without the fix; prefer `class` over `inst`, never `deco` alone), **Logged** (`exotic`/`speculative`/`style`/`test`), or **Waived** (written reason surfaced to user).
- **Re-review**: dispatch a fresh `my-review` only when a Critical/High fix touched code (re-read other fixes inline per `skills/iterative-review/SKILL.md` ("Fresh review")), within the 3-round cap.
- **Risky feature -> `swarm-review`**: run when touching multiple layers (DB+API+UI), auth/permissions, money, personal data (ask owner first what must be clean), migrations, DB engine/pool/timeouts, health/readiness probes, graceful shutdown/lifespan, or outbound HTTP. Never for size alone. Then loop back to step 5.

## 6. Final verification & commit

1. Run full suite (`make test`, `make test-e2e` if defined, `make coverage`, `make docker-build`). Coverage floors are ratchets: raise in the same commit when comfortably above, never lower to turn red green.
2. Check phase DoD explicitly; with AC tracking on, verify every active phase AC via `grep -rE '(^|[^A-Za-z0-9_-])NNN-AC3($|[^A-Za-z0-9_])'` (with prefix if set; missing -> back to step 2).
3. Commit via `smart-commit` (explicit file names, no AI attribution).
4. Repeat per phase. After the final phase: tick active ACs, set `Status: shipped`, update `specs/README.md` and `docs/` if architecture/data model changed, then propose push/MR (merging is always the user's call).

## Output

Report per phase: what was built, tests added, ACs covered, review rounds/findings, coverage delta, DoD verdict, commit, and every waiver explicitly. Close with `skills/my-review/SKILL.md` ("Self-grade") over the whole phase record.
