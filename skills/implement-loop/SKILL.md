---
name: implement-loop
description: Use when implementing a handoff, plan, ticket, or spec autonomously/unattended ("implement loop", "autonomously", "AFK", "take it from here", "build it all"). If pacing is unstated, ask supervised (ship-feature) vs autonomous.
# ToolSearch: T3 tools and SendMessage are deferred and must be loaded before the first call.
allowed-tools: Read, Write, Edit, Bash, Grep, Glob, Agent, SendMessage, Skill, TaskCreate, TaskUpdate, TaskList, AskUserQuestion, ToolSearch, mcp__t3-code__orchestrator_capabilities, mcp__t3-code__delegate_task, mcp__t3-code__task_cancel, mcp__t3-code__task_status, mcp__t3-code__t3_thread_send, TaskStop
version: "1.12.0"
---

# Implement loop

Autonomous phase-by-phase build loop (`dev -> test + guards -> review -> address -> coherence -> commit -> repeat`), closing with a pre-PR `council-review` when available. Escalates on design forks, human-gates push/merge, never lets findings rot. Split with `ship-feature` is pacing only (unattended here vs human-paced there).

## 0. Bootstrap (once)

1. **Source of truth**: read the handoff, plan, ticket, or approved spec in full (ask if missing; never invent scope).
2. **Phases, DoD & ACs**: extract checkable DoDs per phase (derive and confirm if vague). With numbered ACs (`AC1`, `AC2`, ...), track as `<source id>-AC3` (`027-AC3`, `PROJ-123-AC3`, or `<AC prefix>-027-AC3`; agree an ID in §0.6 if the source has none, and assign any unphased AC). If a spec-feature spec lacks numbered ACs, **Covers**, covers an active AC under no **Covers**, or lacks `**AC prefix**` outside this repo, ask in §0.6: upgrade spec or run without AC tracking (upgrade -> once the branch exists, add what is missing, show it, and wait for approval).
3. **Branch / worktree / dev mode**: one feature branch off the stated base.
   - **Isolated worktree** (when requested or main checkout is dirty/busy): `git worktree add -b <branch> <path-outside-repo> <base>`. Use only worktree paths afterwards; never `cd` back to main checkout (until post-merge cleanup in §5) or symlink `node_modules`.
   - **In-place** when clean and isolation not requested. Ask worktree vs in-place and **worker vs inline dev** (suggest worker) in §0.6 unless already stated; record choices on tracking list.
4. **Standing commit authorization**: ask once for autonomous feature-branch commits if not already granted. Push and merge remain gated (§5).
5. **Tracking list**: open a persistent list (tracker ticket or scratch file) for waivers, deferred work, TODOs, and open questions; optionally mirror phases via `TaskCreate`/`TaskList`.
6. **Front-load questions**: scan every phase and ask all foreseeable open questions/forks in **one batch** before coding. Only genuine mid-build forks (§3) or mandatory safety stops (broken upstream hook, push/merge gate) interrupt later.
7. **Spec status**: set `Status: in progress` on spec-feature specs at phase 1 (if outside repo, edit in place without committing and list edits in §5).

## 1. The loop (per slice / phase)

Orchestrator keeps source, DoD, decisions, gate verdicts, and git; heavy tree work runs in subagents so main context lasts.

### 1.1 Dev
Implement the smallest standalone change toward DoD; match surrounding style; comments explain WHY, not WHAT.

In **worker mode**, delegate each slice to a foreground `Agent` (`general-purpose`, no `isolation`) with a brief stating: slice, DoD, covered ACs, required tests + structural/behavioral guards (citing `<source id>-AC3`), relevant §0.6 answers, absolute tree path (`-C <tree>` on every command), applicable rules (including the resolved path of `${CLAUDE_PLUGIN_ROOT}/rules/testing.md` when present, or the §1.2 inline test criteria when standalone), §3 fork list, "no git state changes", and exit contract (`DONE` + files changed, or `BLOCKED: <fork>` + files touched).

- Delivery = tool result or message with `DONE`/`BLOCKED` (backgrounding acks are not replies; caveat in `skills/swarm-review/SKILL.md` ("Spawn the swarm")).
- Before every `Agent`/`SendMessage`, snapshot `HEAD`, branch, `status --porcelain -uall`, and per-dirty-path diff/object digests; on reply, verify `HEAD`/branch unchanged (drift -> stop and surface) and derive changed files from the snapshot delta, never the worker's claim.
- Missing `DONE`/`BLOCKED` or empty delta on `DONE` -> resume once via `SendMessage`; again -> implement inline and say so.
- `BLOCKED` -> answer from §0.6/tracking list or ask user (§3), then resume the same worker via `SendMessage` (unreachable -> fresh worker with `status --porcelain -uall` and "continue, do not restart"). Never trust worker "tests pass"; §1.2 verifies.

### 1.2 Test + dual guards
Apply `${CLAUDE_PLUGIN_ROOT}/rules/testing.md` when present (independent literals, boundary mocks, no test-only prod code, mutation check). Run on every iteration:
- Tests covering changed files (citing `<source id>-AC3` when AC tracking is on) and `pre-commit run --all-files` (if configured). Before each §1.6 commit: **full suite** (including browser/e2e) and **coverage** (must not decrease). A narrow slice scope bounds the deliverable, never verification; report every failing test by name, including pre-existing ones.
- **`Dockerfile` gate**: `make docker-build` whenever packaging/deps/copied files change, and once per phase regardless (Docker unavailable -> report skipped by name).
- **Structural guard** (static invariant: imports, lint, types, API snapshot) **AND behavioral guard** (real end-to-end run asserting observable exit/output).
- Pre-commit outcomes: auto-fix (review + re-stage), project failure (fix via §1.4), upstream broken hook (stop and ask; never `SKIP=`/`--no-verify` without per-turn permission).
- With `Agent`, run gates in a foreground subagent (`-C <tree>`, no edits, no git changes; returns command, exit code, and last 40 lines or full output on failure). Snapshot/compare as in §1.1 (repeated auto-fixes -> broken hook); read verdict from raw output, not summary.

### 1.3 Review
Feature work MUST pass a review before commit. Run `my-review` (default) or `swarm-review` (risk-sensitive: personal data, auth, data loss, infra; never for size alone). Dispatch fresh-agent rounds per `skills/iterative-review/SKILL.md` ("Fresh review").

### 1.4 Address findings
- Fix root cause + real-use edge cases (no edge-case hunt past round 1); triage/log without asking per `skills/my-review/SKILL.md` ("Triage").
- Same point failing twice -> simplify fix/guard before retrying; never stack exceptions or rewrite rules/spec.
- Worker mode: send fixes to the slice's worker via `SendMessage` (fan-out or dead worker -> fresh worker with findings).
- Record every waiver on the tracking list (never silent). Re-run §1.3 only after a Critical/High fix in code; re-read other fixes inline per `skills/iterative-review/SKILL.md` ("Fresh review").

### 1.5 Coherence check
Read the slice's full changed set (`git -C <tree> diff HEAD -- <paths>` + `--no-index` for untracked) end-to-end to confirm logic, non-happy paths, and phase invariants hold as a whole.

### 1.6 Commit & repeat
Commit via `smart-commit` (branch-local autonomous commit, explicit file names, conventional commit, no AI attribution), leaving tree green and guards passing. Repeat for next slice/phase.

## 2. Phase DoD gate

Advance only when measurable DoD, both guards, full suite, and coverage are green; state the check explicitly. With AC tracking on, verify every non-struck phase AC has a citing test via `grep -rE '(^|[^A-Za-z0-9_-])<source id>-AC3($|[^A-Za-z0-9_])'` (keep the pattern: `grep -w '027-AC3'` matches `ACME-027-AC3` too; missing -> back to §1.2, never waived; untestable -> ask per §3). List ACs in the phase-close note and self-grade the phase per `skills/my-review/SKILL.md` ("Self-grade").

## 3. Escalation (design forks)

Stop and ask only on: public signature/interface/schema changes, user-visible runtime behaviour changes, open architectural choices, guard failures implying contract changes, or material spec ambiguities. Decide routine reversible choices, note them, and continue.

## 4. Tracking & fan-out

- Keep the tracking list synced to the tracker ticket, re-evaluate every iteration, and post a short note at each phase close.
- **Wide-phase fan-out** (worker mode, >= 3 slices with disjoint paths): dispatch one §1.1 `Agent` per slice in one message on the **same tree** (no per-worker worktrees), each brief naming owned paths (tests included) and forbidding others. No gates while workers run; after all return `DONE`, verify changed set stays within declared paths (outside -> stop), then run one §1.2 and one §1.3 over the union. Never parallelize phases.

## 5. Pre-PR council, human checkpoint & exit

Per-slice feature-branch commits are autonomous; **push, force-push, tag, and merge are always human-gated**.

**Pre-PR council (when available)**: once all phases meet DoD and before marking shipped or preparing the MR/PR, check that `../council-review/SKILL.md` (resolved from this skill's dir, never the project tree) or `Skill` exposes `skills/council-review/SKILL.md` and that both required seats (per `skills/council-review/SKILL.md` ("Members"); optional seats never gate the check) are reachable via either path:
- **T3**: load `orchestrator_capabilities` via `ToolSearch` (re-calling with `search: "sol"` if needed) and confirm both required seats are listed.
- **CLI fallback** (when T3 is absent or lacks a required seat): `Agent`, `codex`, `jq`, active Codex auth (`codex login status` exits 0, or configured API key/provider), and `codex debug models` (per `skills/council-review/cli-runners.md` ("Model discovery")) returns a valid Sol id.
- **Unavailable** (missing skill, runner, auth, or required seat): skip, state the missing prerequisite, and record it in the closing report.
- **Available**: run `skills/council-review/SKILL.md` over the full feature branch (`merge-base <base> HEAD`..working tree).
  - `Agreed` / `Agreed, waivers recorded`: if code/tests changed, re-run the §2 gate (full suite, coverage, guards, AC citations) before committing; commit any uncommitted council changes (fixes or logged deviations) on the feature branch via `smart-commit` (under §0.4 standing auth; council's `Reviewed-tree:` covers them) and record council waivers on the tracking list.
  - Any non-agreed exit (`Stuck`, `blocked`, or mid-run required-seat failure): stop and surface to the user; do not mark shipped or prepare the MR/PR.

Exit when all phases meet DoD, pre-PR council agreed (or was recorded unavailable), tracking list has only conscious waivers, guards pass, and MR/PR is prepared. With AC tracking on, list every active AC and its citing test; for spec-feature specs, tick active ACs, set `Status: shipped`, update `specs/README.md`, and commit before preparing MR/PR. Leave any unmerged worktree in place until merged; once the merge is verified, remove it without a per-turn gate per the rule below.

<!-- include: skills/smart-commit/SKILL.md#merged-worktree-cleanup -->
**Gateless merged worktree cleanup** (no per-turn git gate): first, from inside `<wt>`, confirm `git status --porcelain --ignored` lists only regenerable artifacts (dependencies, caches, build output); if non-regenerable ignored files (such as `.env`, `.scratchpad/`, `.claude/scratchpad/`, or spikes) exist, keep `<wt>` and report them. Then run from the main checkout (never from inside `<wt>`). Allowed only when all hold: target is the merged task's linked worktree in `git worktree list --porcelain` (never the main checkout, never containing the current working directory per `pwd -P` / `git rev-parse --show-toplevel`, never bound to an active thread/run, not `locked`, and on a non-detached `branch refs/heads/<branch>` that is neither `<base>`, the default branch, nor a sliding mainline `main`/`master`/`develop`/`trunk`/`^v\d+$`); when a remote exists, `git fetch <remote>` succeeds (stop on failure) and `<base-ref>` is `<remote>/<base>` (local `<base>` only with no remote); `<wt-head>` (from `git worktree list --porcelain`) is proven merged into `<base-ref>` either by ancestry (`git merge-base --is-ancestor <wt-head> <base-ref>`) or by a forge lookup (stop on failure) confirming a merged PR/MR targeting `<base>` at exact `<wt-head>` (`gh pr view <branch|pr> --json state,baseRefName,headRefOid` with `state == "MERGED"`, `baseRefName == <base>`, `headRefOid == <wt-head>`; or `glab mr view <branch|iid> -F json` with `state == "merged"`, `target_branch == <base>`, `sha`/`diff_refs.head_sha == <wt-head>`). Remove `<wt>` with `git worktree remove <wt>` (never `--force`; it refuses modified, untracked, or locked trees). Then, if `<branch>` is not checked out elsewhere and `git rev-parse refs/heads/<branch>` still equals `<wt-head>`, delete the local branch with `git branch -d <branch>` (falling back to `git branch -D <branch>` only when `<wt-head>` was proven merged above, by ancestry or forge, e.g. squash/rebase merge or a main checkout lagging behind `<remote>/<base>`). Never delete remote branches, unmerged work, or dirty worktrees.
<!-- /include -->

Close with loop-wide report (phases, guards/coverage, council verdict or skip reason, waivers, logged deviations, MR link) and `skills/my-review/SKILL.md` ("Self-grade").
