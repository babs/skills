---
name: iterative-review
description: Use before /smart-commit when substantial or risky changes need repeated review-and-fix passes until clean ("iterative review", "review until clean", "loop review and fix").
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent, Skill, AskUserQuestion
version: "1.12.0"
---

## Task

Run a review skill (default `/my-review`; fallback `/review`, `/security-review`, or user-specified), fix findings, gate, and repeat until clean. Substitute the project's toolchain for examples below. Follow doctrine in `skills/my-review/SKILL.md` ("Scope on a feature branch"), `skills/my-review/SKILL.md` ("Invariant audit"), `skills/my-review/SKILL.md` ("Triage"), `skills/my-review/SKILL.md` ("The evidence bar"), `skills/my-review/SKILL.md` ("The fix bar"), and `skills/my-review/SKILL.md` ("Comments: constraint, not justification").

## Do not stop at the review

The review report is input to step 2, not the deliverable: triage and fix in the same turn without asking for confirmation. Stop a turn only on an exit condition (Empty / Iteration cap / Oscillation / Scope ratchet / Cold review missing), a user interruption, or an explicit escalation on a gate failure.

## Loop

Before round 1, resolve `<base>` SHA per `skills/my-review/SKILL.md` ("Scope on a feature branch") (`git merge-base <ref> HEAD` for a feature, or `<pre-fix-sha>` for a PR/review fix; always the resolved SHA, never the moving ref), freeze `Intent` (original problem or exact accepted review items only; never mechanisms added during the loop), `Out of scope`, and baseline diff size from `<tree>` (`git -C <tree> diff --shortstat <base>` plus untracked added lines via `git -C <tree> ls-files --others --exclude-standard -z | { s=0; while IFS= read -rd '' f; do read -r n _ < <(git -C <tree> diff --no-index --numstat -- /dev/null "$f" || true); if [[ $n =~ ^[0-9]+$ ]]; then s=$((s+n)); fi; done; echo "$s"; }`). Max 3 fresh-agent rounds (round 2+ only after a Critical/High fix in code; see [Fresh review](#fresh-review)):

1. **Assess**: dispatch review per [Fresh review](#fresh-review), capture all findings, and proceed straight to step 2.
2. **Triage** by category (`skills/my-review/SKILL.md` ("Triage")):
   - **Fix**: in-scope Critical/High (`doc-fact` included), Medium/Low `bug`, `security` or `doc-form`, or lint/test-blocking style (all caused or worsened by this diff or inside frozen `Intent`).
   - **Log**: non-blocking Medium/Low `exotic`, `speculative`, `style`, or `test`, plus any finding of any severity or category reproducing identically on base without being worsened by this diff and sitting outside frozen `Intent` (one line where Triage specifies; not re-raised without new evidence; except pre-existing `security`, which is reported to the user only, never in a tracked log or PR text).
   - **Accept**: acceptable trade-off; record why in triage table and commit body (code comment only for non-derivable constraints).
   - **Escalate**: design decision or out-of-scope expansion; surface to the user.
3. **Print triage table** (`| Finding | Bucket | Fix / Comment / Reason |`) as informational output, then immediately execute step 4 without pausing.
4. **Fix** Fix-bucket items only, with minimal diffs and no unrelated refactors. If a round-N fix triggers a round-(N+1) Critical/High, first try deleting or narrowing that round-N mechanism when doing so closes both findings. Stop (**Scope ratchet**, defined in [Exit, oscillation & scope](#exit-oscillation--scope)) instead of applying or looping if any trigger holds.
5. **Gate** before re-assessing: build, static analysis, unit/integration tests covering changed files (full suite + browser/e2e once before handback, not every round), concurrency checks if supported, project lint gate (`pre-commit run --all-files` or repo lint target), and doc-alignment spot-check. Stay in Fix if any gate fails. Then compare current added lines (tracked + untracked) against baseline (cut if diff grew) and stop (**Scope ratchet**) before step 6 if the size trigger holds.
6. **Re-assess**: next round per [Fresh review](#fresh-review).

## Fresh review

Each review round runs in a fresh foreground `Agent` (`general-purpose`, no `isolation`: `worktree` reviews HEAD without uncommitted work; never message an earlier reviewer). Prompt contract and backgrounding caveat: `skills/swarm-review/SKILL.md` ("Spawn the swarm"); delivery = tool result or message carrying the report.

Prompt must specify:
- invoke the named review skill via `Skill`, on behalf of this skill (no fix-scope menu, no self-grade, no cold `resiliency`);
- absolute path of the reviewed tree (`-C <tree>` / absolute paths on every command; cwd resets between Bash calls);
- base ref, frozen `Scope` (`feature review` or `review-fix only: verify accepted review items and regressions from Base; earlier branch commits stay out of scope`), `Intent`, `Out of scope`, and `Baseline` (tracked + untracked), plus spec/phase/AC IDs if any, and 1-line project profile (what, who, real threat model);
- round 2+: scope is earlier fix hunks, their callers, and their callees only; pass `Accept`/`Log` waivers with reasons (re-raised only on new evidence);
- edit nothing in that tree (run auto-fixing gates in a throwaway worktree);
- return the report verbatim ending with `Reviewed-tree:` (`skills/my-review/SKILL.md` ("Output")).

**Cold reviewer**: in round 2 when a report names an invariant (`Invariants` line missing or not `none`) or a fix changed one, and always in round 3, dispatch a second agent in the same message. It counts in the same round. With `swarm-review` as the named skill, the scoped reviewer of round 3 invokes `my-review`.
- Prompt: the round 1 prompt (full resolved diff from `<base>`, keeping round-1 frozen `Scope`, `Intent`, `Out of scope`, and `Baseline`, never widening past `<base>` on a review-fix), invoking `my-review` (else the fallback skill), with no round number, earlier finding, fix, or waiver, plus "run the call trace" (`skills/my-review/SKILL.md` ("Call trace")), "flag any mechanism or file beyond frozen Intent", and "run no full suite or exclusive resource (DB, fixed port), label those checks `[unverified]`".
- Drop its re-raised waivers unless they carry new evidence.
- Undelivered or digest mismatch after the re-dispatch: never review inline instead; exit **Cold review missing**: no stamp, no commit, user decides.

On return: recompute `Reviewed-tree:` in the tree and require equality (mismatch/missing -> re-dispatch once with path restated; still bad -> review inline and say so, cold reviewer excepted). Print each returned report in full verbatim, dedupe findings; fix decisions stay here.

- New fresh round only after a Critical/High fix in code. Any other post-review edit (non-C/H fix, doc fix, logged deviation) is re-read inline: print diff, run covering tests + cite command/result, restamp `Reviewed-tree:`.
- Cap: 3 fresh rounds per reviewed unit (inline re-reads do not count).
- Cap reached with Fix-bucket Critical/High open: no commit, user decides. Sweep dead reviewer worktrees after each round (`skills/my-review/SKILL.md` ("The evidence bar")). No `Agent` tool -> review inline, without the cold reviewer, and say so.

## Exit, oscillation & scope

- **Exit**: **Empty** (last round raised no Fix-bucket Critical/High in code, any doc-only or non-C/H fix re-read inline, no Escalate open, gate green, every remaining finding is Log/Accept or reported to the user as pre-existing `security`), **Iteration cap** (3 rounds -> summarize + hand back "escalation needed"), **Oscillation** (a fix would reverse a prior round's fix while reopening its finding -> stop and surface design disagreement), **Scope ratchet** (a fix would, outside frozen `Intent`, invent a new persistent mechanism such as an on-disk marker, lock type, protocol, or schema/migration or pull in an untouched subsystem; a round-N fix causes a round-(N+1) Critical/High that cannot be resolved by deleting, narrowing, or correcting it in place without adding another layer on top; or current added lines tracked + untracked exceed **200** and **2x** baseline, where user approval to continue sets current size as the new baseline while `Intent` stays frozen -> stop and surface baseline vs current diff + KISS narrow option, no stamp, no commit, user decides), or **Cold review missing** (no stamp, no commit, user decides). Keep a 1-line-per-fix log across rounds.
- **Scope**: resolved round-1 diff per `skills/my-review/SKILL.md` ("Scope on a feature branch") (`<merge-base>...HEAD` + uncommitted for a feature, or `<pre-fix-sha>..working tree` for a PR/review fix) in round 1; fix hunks + callers + callees in round 2+ (cold reviewer: resolved round-1 diff, never widening past `<base>`). Skip untouched pre-existing failures unless gate-blocking (suppress via commented config, flag in summary). Update docs only when behavior changed or a finding requires it; note unrelated doc drift.
- **Commit policy**: never commit between rounds unless asked; hand back changes visible in the tree.

## Round summary & exit

End each round (after Gate passes) with `| Finding | Bucket | Outcome |`, base ref, gate result, baseline vs current diff size (tracked + untracked), and a 1-line oscillation note.

At an **Empty** loop exit, stamp the clean tree (omit on any other exit):

<!-- include: skills/my-review/SKILL.md#reviewed-tree -->
**Stamp the reviewed tree** (includes untracked files; recomputed by `smart-commit` step 4b; re-emit after any fix):

```bash
echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
```
<!-- /include -->

Close the loop (once at exit, not per round) with `skills/my-review/SKILL.md` ("Self-grade") covering the whole loop record. Skip grading if nothing landed (escalation exit).
