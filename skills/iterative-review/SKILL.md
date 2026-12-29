---
name: iterative-review
description: Use before /smart-commit when substantial or risky changes need repeated review-and-fix passes until clean ("iterative review", "review until clean", "loop review and fix").
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent, Skill, AskUserQuestion
version: "1.11.0"
---

## Task

Run a review skill (default `/my-review`; fallback `/review`, `/security-review`, or user-specified), fix findings, gate, and repeat until clean. Substitute the project's toolchain for examples below. Follow doctrine in `skills/my-review/SKILL.md` ("Scope on a feature branch"), `skills/my-review/SKILL.md` ("Invariant audit"), `skills/my-review/SKILL.md` ("Triage"), `skills/my-review/SKILL.md` ("The evidence bar"), `skills/my-review/SKILL.md` ("The fix bar"), and `skills/my-review/SKILL.md` ("Comments: constraint, not justification").

## Do not stop at the review

The review report is input to step 2, not the deliverable: triage and fix in the same turn without asking for confirmation. Stop a turn only on an exit condition (Empty / Iteration cap / Oscillation / Cold review missing), a user interruption, or an explicit escalation on a gate failure.

## Loop

Max 3 fresh-agent rounds (round 2+ only after a Critical/High fix in code; see [Fresh review](#fresh-review)):

1. **Assess**: dispatch review per [Fresh review](#fresh-review), capture all findings, and proceed straight to step 2.
2. **Triage** by category (`skills/my-review/SKILL.md` ("Triage")):
   - **Fix**: Critical/High (`doc-fact` included), Medium/Low `bug`, `security` or `doc-form`, or lint/test-blocking style.
   - **Log**: non-blocking Medium/Low `exotic`, `speculative`, `style`, or `test` (one line where Triage specifies; not re-raised without new evidence).
   - **Accept**: acceptable trade-off; record why in triage table and commit body (code comment only for non-derivable constraints).
   - **Escalate**: design decision or out-of-scope expansion; surface to the user.
3. **Print triage table** (`| Finding | Bucket | Fix / Comment / Reason |`) as informational output, then immediately execute step 4 without pausing.
4. **Fix** Fix-bucket items only, with minimal diffs and no unrelated refactors.
5. **Gate** before re-assessing: build, static analysis, unit/integration tests covering changed files (full suite + browser/e2e once before handback, not every round), concurrency checks if supported, project lint gate (`pre-commit run --all-files` or repo lint target), and doc-alignment spot-check. Stay in Fix if any gate fails.
6. **Re-assess**: next round per [Fresh review](#fresh-review).

## Fresh review

Each review round runs in a fresh foreground `Agent` (`general-purpose`, no `isolation`: `worktree` reviews HEAD without uncommitted work; never message an earlier reviewer). Prompt contract and backgrounding caveat: `skills/swarm-review/SKILL.md` ("Spawn the swarm"); delivery = tool result or message carrying the report.

Prompt must specify:
- invoke the named review skill via `Skill`, on behalf of this skill (no fix-scope menu, no self-grade, no cold `resiliency`);
- absolute path of the reviewed tree (`-C <tree>` / absolute paths on every command; cwd resets between Bash calls);
- base ref, plus spec/phase/AC IDs if any, and 1-line project profile (what, who, real threat model);
- round 2+: scope is earlier fix hunks, their callers, and their callees only; pass `Accept`/`Log` waivers with reasons (re-raised only on new evidence);
- edit nothing in that tree (run auto-fixing gates in a throwaway worktree);
- return the report verbatim ending with `Reviewed-tree:` (`skills/my-review/SKILL.md` ("Output")).

**Cold reviewer**: in round 2 when a report names an invariant (`Invariants` line missing or not `none`) or a fix changed one, and always in round 3, dispatch a second agent in the same message. It counts in the same round. With `swarm-review` as the named skill, the scoped reviewer of round 3 invokes `my-review`.
- Prompt: the round 1 prompt (full scope), invoking `my-review` (else the fallback skill), with no round number, earlier finding, fix, or waiver, plus "run the call trace" (`skills/my-review/SKILL.md` ("Call trace")) and "run no full suite or exclusive resource (DB, fixed port), label those checks `[unverified]`".
- Drop its re-raised waivers unless they carry new evidence.
- Undelivered or digest mismatch after the re-dispatch: never review inline instead; exit **Cold review missing**: no stamp, no commit, user decides.

On return: recompute `Reviewed-tree:` in the tree and require equality (mismatch/missing -> re-dispatch once with path restated; still bad -> review inline and say so, cold reviewer excepted). Print each returned report in full verbatim, dedupe findings; fix decisions stay here.

- New fresh round only after a Critical/High fix in code. Any other post-review edit (non-C/H fix, doc fix, logged deviation) is re-read inline: print diff, run covering tests + cite command/result, restamp `Reviewed-tree:`.
- Cap: 3 fresh rounds per reviewed unit (inline re-reads do not count). Reversing an earlier round's fix = design disagreement: stop and surface.
- Cap reached with Critical/High open: no commit, user decides. Sweep dead reviewer worktrees after each round (`skills/my-review/SKILL.md` ("The evidence bar")). No `Agent` tool -> review inline, without the cold reviewer, and say so.

## Exit, oscillation & scope

- **Exit**: **Empty** (no Critical/High, gate green, remaining Medium/Low are Log/Accept), **Iteration cap** (3 rounds -> summarize + hand back "escalation needed"), **Oscillation** (a fix would reverse a prior round's fix -> stop and surface design disagreement), or **Cold review missing** (no stamp, no commit, user decides). Keep a 1-line-per-fix log across rounds.
- **Scope**: whole feature (`<merge-base>...HEAD` + uncommitted) in round 1; fix hunks + callers + callees in round 2+ (cold reviewer: whole feature). Skip untouched pre-existing failures unless gate-blocking (suppress via commented config, flag in summary). Update docs only when behavior changed or a finding requires it; note unrelated doc drift.
- **Commit policy**: never commit between rounds unless asked; hand back changes visible in the tree.

## Round summary & exit

End each round (after Gate passes) with `| Finding | Bucket | Outcome |`, base ref, gate result, and a 1-line oscillation note.

At loop exit, stamp the clean tree:

<!-- include: skills/my-review/SKILL.md#reviewed-tree -->
**Stamp the reviewed tree** (includes untracked files; recomputed by `smart-commit` step 4b; re-emit after any fix):

```bash
echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
```
<!-- /include -->

Close the loop (once at exit, not per round) with `skills/my-review/SKILL.md` ("Self-grade") covering the whole loop record. Skip grading if nothing landed (escalation exit).
