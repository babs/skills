---
name: swarm-review
description: Use before commit for risk-sensitive changes (personal data, auth, data loss, infra) or when asked for a multi-angle review ("swarm review", "multi-angle review", "parallel review", `/swarm-review`).
allowed-tools: Bash(git diff *), Bash(git status *), Bash(git worktree *), Bash(git log *), Bash(git rev-parse *), Bash(git merge-base *), Bash(git branch *), Bash(git ls-files *), Bash(git range-diff *), Bash(gh pr *), Bash(glab mr view *), Bash(glab mr diff *), Bash(echo *), Read, Grep, Glob, Agent, SendMessage
version: "1.15.0"
---

# Swarm Review

Dispatch parallel review agents over the same scope (one per selected lens), then consolidate into one prioritised report. Prefer over `my-review` when risk warrants lens-by-lens depth.

- **Lens selection**: always `functional`, `resiliency`, `tests-coverage`, and `code-quality+global-coherence` (one agent). Add `security` only with a network, auth, untrusted-input, secret, personal-data, or infra surface; add `documentation` only when docs, specs, comments, or described behaviour changed. Name skipped lenses and why. If the user asks for "all seven", run all seven separately.
- **Round cap (max 2 swarm rounds)**: round 2 only after a Critical/High fix in code (covering fix hunks, callers, and callees only, except a cold `resiliency`); other fixes re-read inline per `skills/iterative-review/SKILL.md` ("Fresh review"). After round 2, use a single fresh `my-review` agent if needed, with the cold reviewer prompt of `skills/iterative-review/SKILL.md` ("Fresh review"), except that it holds the execution token. "Until clean" stops at the first round with no Fix-bucket Critical/High.
- **Cold `resiliency`** (skip when the brief says "no cold `resiliency`"): in round 2, when round 1 names an invariant or a fix changed one, give this lens the full scope resolved in round 1 with its diff recaptured (never widening past round-1 `<base>` on a review-fix), the frozen round-1 `Intent`, `Out of scope`, and `Baseline`, a summary naming no earlier fix, finding, or waiver, the text of `skills/my-review/SKILL.md` ("Call trace") as an order without its opening condition, and the instruction to flag any mechanism or file beyond frozen `Intent`. Drop re-raised waivers from this lens and from the agent after round 2 unless they carry new evidence. Either one `NOT DELIVERED`: say "cold review missing" and omit the stamp.

## Scope resolution

1. Use explicit user scope if given: paths/globs, branch range, commit range, or PR (`gh pr diff <n>` / `gh pr view <n>`, using the PR's own `baseRefName`, never local `HEAD`); when reviewing fixes to PR/MR or external review comments, use `<pre-fix-sha>..working tree` per step 2 even if the user named the PR, unless they explicitly asked to re-review the whole PR.
2. Otherwise (or when only paths/globs are given in step 1), resolve `<base>` SHA per `skills/my-review/SKILL.md` ("Scope on a feature branch") (resolved `merge-base` SHA for a feature review, or `<pre-fix-sha>` when reviewing fixes to PR/MR or external review comments; never the moving ref) and capture `<base>..working tree` (`git diff <base>`, `git status --porcelain`).
3. Freeze `Intent` (original problem or exact accepted review items only), `Out of scope`, and `Baseline` diff size (reuse the brief's `Baseline` if provided; else from repo root record tracked `git diff --shortstat <base> [-- <pathspec>...]` using the resolved `<base>` SHA, or the resolved range on an explicit range/PR scope, plus untracked added lines when the resolved scope includes the working tree, via `git ls-files --others --exclude-standard -z [-- <pathspec>...] | { s=0; while IFS= read -rd '' f; do read -r n _ < <(git diff --no-index --numstat -- /dev/null "$f" || true); if [[ $n =~ ^[0-9]+$ ]]; then s=$((s+n)); fi; done; echo "$s"; }`), capture exact diff, changed-file list, and 1-paragraph change summary; pass verbatim to every subagent (plus feature-wide context if user narrowed scope). Empty scope -> stop and say so.

## Spawn the swarm

Read [lenses.md](lenses.md) for each lens's verbatim stance and focus checklist. Sweep dead reviewer worktrees before spawning and after collecting, only your own lenses' when invoked by another skill (`skills/my-review/SKILL.md` ("The evidence bar")).

Send **one** message with one `Agent` (`subagent_type: "general-purpose"`, `run_in_background: false`) per selected lens. **Do not assume synchronous spawn took**: if the tool returns a running/mailbox ack, the agent was backgrounded and its report arrives later as a message alongside idle/status events. Always use the collection ledger below.

Each self-contained prompt MUST include:
- **Role & verbatim stance** from [lenses.md](lenses.md) + focus checklist; border findings tagged `[overlap:<lens>]` without expanding. For `tests-coverage`, pass the resolved path of `${CLAUDE_PLUGIN_ROOT}/rules/testing.md` when present.
- **Scope block**: frozen `Intent`, `Out of scope`, and `Baseline`, diff, file list, change summary, scope context ("review the feature as a whole; earlier branch commits are in scope" on a feature review, or "review-fix only: verify each accepted review item and regressions from `<pre-fix-sha>`; earlier branch commits stay out of scope" on a PR/review fix), and 1-line project profile (what, who, real threat model). Re-reviews: prior fixes + logged waivers, scoped to fix hunks, callers, and callees only (except a cold `resiliency`).
- **Output contract**: format from `template.md`, category per `skills/my-review/SKILL.md` ("Triage"), `file:line`, tiered fix (`skills/my-review/SKILL.md` ("The fix bar")), the `Invariants` line (`resiliency` only), and complexity index (`cx:S` single-file/localized, `cx:M` multi-site/new test, `cx:L` design/cross-cutting; independent of severity). No prose preamble, no finding IDs (consolidator numbers after dedup).
- **Delivery channel**: final message, or `SendMessage` to `main` if backgrounded. State "did not run" rather than reconstructing from memory.
- **Execution mandate** (`skills/my-review/SKILL.md` ("The evidence bar")): run code/tests/builds/guards; every Critical/High carries command + output or `[unverified]`. Pass repo path, scratch dir, and tool availability.
- **Execution token**: only `tests-coverage` runs the full suite or exclusive-resource checks (DB, fixed port, build cache); other lenses label those `[unverified]`. Any lens may break a guard in its own throwaway worktree (`review-wt-<short-sha>-<lens>-$$`), removed immediately after.

## Collect

Track a ledger of selected lenses. A lens has delivered **only** when you hold its findings text (`Agent` tool result or message carrying findings). Idle/status/stop notifications are never delivery.

- Missing after 15 min past peer delivery (past launch for an agent running alone) -> re-request once naming delivery channel and output contract.
- Still missing 10 min later -> record `NOT DELIVERED` (never synthesize findings; verdict cannot be `ship` while any lens is missing).

## Consolidate

1. Merge findings by severity (Critical -> Low -> Positive), tagged with category (`skills/my-review/SKILL.md` ("Triage")), lens(es), `cx:S|M|L`, `file:line` (drop or re-query any finding lacking `file:line`), and `→ **Fix (inst|class|log):**`.
2. Deduplicate same `file:line` + root cause (list all raising lenses), then assign stable IDs (`C1..`, `H1..`, `M1..`, `L1..`).
3. Question live lenses via `SendMessage` on contradictions, missing evidence on Critical/High, or unclear fix tier/cost. Never publish a finding you do not believe.
4. Render using [template.md](template.md): scope (base ref, head ref, file count), 2-3 sentence summary + verdict (`ship` | `ship-with-followups` | `block`), the `Invariants` line from `resiliency`, findings (`None.` if empty), per-lens micro-summary at bottom, and:

<!-- include: skills/my-review/SKILL.md#reviewed-tree -->
**Stamp the reviewed tree** (includes untracked files; recomputed by `smart-commit` step 4b; re-emit after any fix):

```bash
echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
```
<!-- /include -->

## Report, fix scope & release

- **Report before acting**: print the full consolidated report and **stop** (do not edit files in the same turn, unless invoked from a loop like `iterative-review`/`implement-loop`/`ship-feature` that acts by design).
- **Fix scope**: follow `skills/my-review/SKILL.md` ("Fix scope") (option 5 should weigh `cx:S|M|L` against severity; skip menu and hand back when invoked from a loop). Hand grade inputs (which lens caught what, any `NOT DELIVERED` lens) to `skills/my-review/SKILL.md` ("Self-grade"); never grade Process above what delivered lenses could see.
- **Release the swarm**: keep agents alive while questioning/challenging findings; send `SendMessage` `shutdown_request` to every agent as soon as scope is decided (or immediately for `NOT DELIVERED` / dismissed lenses).
