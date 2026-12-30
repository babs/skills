---
name: council-review
description: Cross-provider review loop (Claude Opus, GPT Sol, optional Gemini Neon) before commit ("council", "quorum review", "review with Sol/Codex/Gemini", `/council-review`).
# ToolSearch: T3 tools and SendMessage are deferred and must be loaded before the first call.
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent, AskUserQuestion, ToolSearch, mcp__t3-code__orchestrator_capabilities, mcp__t3-code__delegate_task, mcp__t3-code__task_cancel, mcp__t3-code__task_status, mcp__t3-code__t3_thread_send, SendMessage, TaskStop
version: "1.6.0"
---

# Council review

Run Claude Opus, GPT Sol, and (when available) Gemini Neon in parallel over the same tree. On contested Critical/High findings, split verdicts, or lone-seat Fix-bucket findings, run a rebuttal round (N.5). Consolidate, fix, gate, and repeat with fresh rounds until all seated members approve.

## Members

| Seat | Default | Effort |
|---|---|---|
| Claude | latest Claude Opus | `high` |
| Codex | `gpt-6.1-sol` (`<sol-id>`) | `high` (never `ultra`: it delegates) |
| Gemini (optional) | latest Gemini Neon | `high` (`thought_level` in T3, CLI id suffix) |

- User-named models override defaults, except `gpt-6.2-sol` which never sits (say so and use default).
- Resolve exact ids each run (`orchestrator_capabilities` in T3, re-calling with `search: "sol"` for Codex; CLI discovery in [cli-runners.md](cli-runners.md)). Never pass unlisted ids. `<sol-id>` = user-named Sol (bar `gpt-6.2-sol`), else `gpt-6.1-sol` if listed, else highest `sort -V` listed Sol != `gpt-6.2-sol`. Always pass explicit model id (`target.model` / `-m`).
- Unreachable Claude or Codex = blocker (report and stop; never substitute or run single-seat). Unreachable Gemini = omit seat and note why; never substitute another Gemini.

## 1. Before round 1

1. Resolve scope and `<base>` SHA per `skills/my-review/SKILL.md` ("Scope on a feature branch") (`git merge-base <ref> HEAD` on a feature review, or `<pre-fix-sha>` on a PR/MR/external review-fix; always the resolved SHA, never the moving ref).
2. Fix already-known issues (open PR comments, red checks) first. Empty diff -> stop.
3. Run project gate (build, lint, tests, `pre-commit run --all-files`); note pre-existing failures replayed on base. Put results in brief so seats do not rerun exclusive suites.
4. Freeze `Intent` (original user/maintainer problem or exact accepted review items only; never mechanisms or guards added during the loop), `Out of scope`, and stop condition in 1-3 sentences before round 1, and record baseline diff size from `<tree>` against resolved `<base>` SHA: `git -C <tree> diff --shortstat <base>` plus untracked added lines (`git -C <tree> ls-files --others --exclude-standard -z | { s=0; while IFS= read -rd '' f; do read -r n _ < <(git -C <tree> diff --no-index --numstat -- /dev/null "$f" || true); if [[ $n =~ ^[0-9]+$ ]]; then s=$((s+n)); fi; done; echo "$s"; }`). Never expand `Intent` across rounds. (In-scope Critical/High and `doc-form` are always fixed; pre-existing base defects follow `skills/my-review/SKILL.md` ("Triage"); other Medium/Low outside stop condition are logged.) Never review tabular data item-by-item in council (only disputed items).
5. Resolve `<method>` = abs path to `../my-review/` from this skill's dir, never the tree under review; verify `SKILL.md` and `template.md` readable or stop.
6. Create `<scratch>` via `mktemp -d "$(git -C <tree> rev-parse --absolute-git-dir)/council-review.XXXXXX"` (does not move `Reviewed-tree:`); remove at end (`chmod -R u+rwx` first).

## 2. Dispatch a round

Read [prompts.md](prompts.md) ("Round N brief") and send one call per seat in parallel.

**Cold seat**: in round 2 when a report names an invariant (`Invariants` line missing or not `none`) or a fix changed one, and always from round 3, one seat gets the cold brief ([prompts.md](prompts.md) ("Cold seat brief")): Codex on even rounds, Claude on odd ones (swap when that seat holds an open dispute and the other does not). The cold seat stays bounded to the step-1.1 `<base>` (never widening past `<base>` onto already-reviewed branch commits on a review-fix). The other seats get the round N brief.

- **T3** (`orchestrator_capabilities` lists Claude + Codex): `delegate_task` per seat with `role: "review"`, `mode: "async"`, `isolation: "shared"`, explicit `target.providerInstanceId` + `target.model`, effort option (`reasoningEffort` / `effort` / `thought_level` for `antigravity`), fresh `clientRequestId`. Keep `taskId` and `childThreadId`. Never `t3_thread_send` a review except in 3b. If T3 lacks/refuses Gemini, fall back to CLI if available, else omit.
- **Elsewhere**: run per [cli-runners.md](cli-runners.md) ("Round N dispatch").

Wait for completion notices; do not poll or edit the tree while a round runs.

## 3. Collect

Delivery = holding the report text (status/idle events are not delivery; fetch missing T3 text once via `task_status`). Missing/error/timeout/empty file -> stop by launch handle (`task_cancel` / `TaskStop` / kill PID) and re-dispatch once. Still missing -> `NOT DELIVERED` (Claude/Codex: stop and report; Gemini: drop seat and note).

Recompute `Reviewed-tree:` and require equality (mismatch -> re-dispatch once, else `NOT DELIVERED`). Then remove the worktrees this round's seats left (`review-wt-*-<run>-*`, `<run>` = the `<scratch>` suffix).

Match cold-seat findings to the ledger before 3b, and again on that seat's N.5 delta: drop `accepted:`/`logged:` items without new evidence; a `CHANGES` resting only on them counts as `APPROVE` (say so).

## 3b. Rebuttal (round N.5)

Run at most once per round (outside budget, tree untouched) when any holds after step 3 waiver matching: (a) a seat contradicts another's Critical/High, or seats differ by 2+ severity levels across the High line; (b) verdicts are split (at least one `APPROVE` and one `CHANGES`); or (c) a Fix-bucket finding is raised by only one seat (especially the cold seat). Skip when no Fix-bucket finding is open and neither (a) nor (b) holds, or when every Fix-bucket finding is raised by 2+ seats with neither (a) nor (b). Recompute `Reviewed-tree:` before sending (moved -> stop).

Dispatch [prompts.md](prompts.md) ("Round N.5 rebuttal brief") in each seat's existing session in parallel:
- `delegate_task`: `t3_thread_send` (`mode: "queue"`, new `clientRequestId`, never `freshContext`).
- `Agent`: `SendMessage` to agent id.
- CLI (`codex exec` / `agy`): resume per [cli-runners.md](cli-runners.md) ("Round N.5 rebuttal").

Missing/error/timeout/digest mismatch -> stop N.5 handle, no retry, keep round N report (noted). Otherwise apply delta to round N report, recompute `Reviewed-tree:` (moved -> stop), and count as 1 reply in step 6.

## 4. Consolidate and triage

Print every report in full (including N.5 deltas), then one merged table (`| ID | Sev | Seats | Finding | Bucket | Fix / reason |`). Dedupe on `file:line` + root cause (`Seats` = `all` or raising seats), verify every finding yourself (a finding raised by every seat is not proof; a single-seat finding is not noise), bucket per `skills/iterative-review/SKILL.md` ("Loop") step 2 (Medium/Low other than `doc-form` outside step-1.4 stop condition -> **Log**; any finding reproducing identically on `<base>` without being worsened by this diff and outside frozen `Intent` -> **Log / out of scope**, never **Fix**, regardless of severity, except pre-existing `security` which is reported to the user only, never in a tracked log or PR text), show both sides + evidence on contradictions. Proceed straight to step 5.

## 5. Fix and gate

Apply smallest fix per Fix row (`skills/my-review/SKILL.md` ("The fix bar"); prefer delete/narrow over new helpers/locks/options). When a fix added in round N triggers a round-(N+1) Critical/High, first try deleting or narrowing that round-N mechanism if doing so still closes both findings. Disagree only with evidence; do not agree just to end the loop. Re-run gate (stay in step 5 until no new failure vs step 1.3) and compare current added lines against step 1.4 baseline using the same resolved `<base>` SHA (tracked `git -C <tree> diff --shortstat <base>` + untracked lines; cut if diff grew).

**Scope-ratchet stop (hard circuit-breaker, never silently push through):** stop and surface to the user instead of applying or looping when any holds:
- a fix would, outside frozen `Intent`, invent a new persistent mechanism (on-disk marker, lock type, protocol, schema/migration) or pull in an untouched subsystem;
- **fix-on-fix**: a round-N fix generates a round-(N+1) Critical/High that cannot be resolved by deleting, narrowing, or correcting it in place without adding another layer on top;
- current added lines (tracked + untracked) exceed **200** and **2x** the step 1.4 baseline (once the user approves continuing, current size becomes the new baseline while `Intent` stays frozen);
- a fix would reverse an earlier round's fix while reopening its finding (design disagreement).

## 6. Next round or stop

Budget: 3 rounds (up to 5 for security/auth/permissions/data-loss/concurrency with an evidenced Critical/High open, or when asked). **Hard checkpoint at round 5**: never exceed 5 rounds without a fresh user checkpoint showing baseline vs current diff size (tracked + untracked), open findings, and a KISS narrow/reset option; each user extension grants at most +2 rounds before the next checkpoint (never unbounded). Local/single-user/read-only threat model: attackers who already write the user's home are `exotic` (logged). First matching row wins:

| State | Action |
|---|---|
| Every seat `APPROVE` on current digest, no Fix-bucket Critical/High, Escalate, or scope-ratchet stop open, every remaining finding Logged/Accepted or reported to the user (pre-existing `security`), gate green | **Agreed** (or **Agreed, waivers recorded** if any finding is Logged/Accepted). Stop. |
| Every seat `APPROVE` in last round, post-round edits touch non-code only (`skills/my-review/SKILL.md` ("Triage")) and are limited to logged deviations or `doc-form` fixes that add or change no requirement, decision, command, or step, no Fix-bucket Critical/High, Escalate, or scope-ratchet stop open, every remaining finding Logged/Accepted or reported to the user (pre-existing `security`), gate green | **Agreed** (or **Agreed, waivers recorded** if any finding is Logged/Accepted). Stop. Re-read post-round doc edits inline (diff + targeted tests). |
| Escalate or scope-ratchet stop open, item disputed after 2 replies, or budget spent | **Stuck.** Show each side (or baseline vs current diff + KISS narrow option) in 2-3 lines; user decides. |
| Any seat `CHANGES`, any other post-round edit, or item disputed | Next round (fresh dispatch for every seat). |
| Any other state | **Stuck.** |

Never commit or push between rounds.

## 7. Report

Print exit summary per [prompts.md](prompts.md) ("Final report template"). Stamp `Reviewed-tree:` on an `agreed` or `agreed, waivers recorded` exit (when digest matches last round or eligible post-round doc edits were re-read inline); omit on any other exit.

<!-- include: skills/my-review/SKILL.md#reviewed-tree -->
**Stamp the reviewed tree** (includes untracked files; recomputed by `smart-commit` step 4b; re-emit after any fix):

```bash
echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
```
<!-- /include -->

Close at exit (not per round) with `skills/my-review/SKILL.md` ("Self-grade") ("What the machinery caught" names the seat).
