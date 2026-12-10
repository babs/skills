---
name: ship-feature
description: >-
  Use when the user says "implement the spec", "build feature NNN", "ship it", or asks to implement
  work that has a file in specs/ and has said they stay in the loop. Implements the approved spec
  phase by phase with the full quality loop (tests, review until no Critical/High, swarm-review for risky
  features, smart-commit), human-paced. If the user asks for autonomous, unattended, or AFK
  execution, says "take it from here", "do the whole thing", "I'll check back later", or hands the
  work and leaves — use implement-loop instead, even when a specs/ file exists. Mode not stated →
  ask one question, supervised or autonomous; never default to either loop.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep, Agent, Skill, AskUserQuestion
version: "1.10.0"
---

# Ship a feature — the quality loop

Code that compiles is not the deliverable. Code that is specified, tested, reviewed, has every finding
addressed, and is committed with an honest message — that is the deliverable.

The loop, per phase of the spec:

```
implement → tests → run tests → my-review → fix per triage → my-review (C/H fixed?) → [swarm-review] → tests + coverage → smart-commit
```

## 0. Before touching code

1. **Read the spec** (`specs/NNN-*.md`). No spec → run `spec-feature` first. Do not implement from a
   chat message; that is how you build the wrong thing very efficiently.
2. **Refuse a spec with open questions.** Status must be `approved` and the Open questions list empty.
   If it is not, surface it and stop.
3. **Check the ACs.** ACs not numbered, a phase without **Covers**, an AC not struck through under
   no **Covers**, or a spec kept outside this repo with no `**AC prefix**` line → ask the user:
   upgrade the spec, or go on without AC tracking. Upgrade → once the branch exists, add what is
   missing, show it, wait for approval. AC tracking is on when the ACs are numbered and the user
   did not decline it.
4. **Read the code you are about to change**, plus `AGENTS.md` and the applicable rules. Match the
   surrounding style — a feature that reads like a foreign body is a review finding on its own.
5. **Branch.** Feature work never lands on the default branch directly.

6. **Set `Status: in progress`** on the spec as you start phase 1 — a half-built spec that still reads
   `approved` is indistinguishable from one nobody has touched.

Work **one phase at a time**. A phase ends green and committed before the next one starts, so every
commit is a safe rollback point.

## 1. Implement

If the phase declares a **Data model impact** other than "None", schema change and model change ship
together, migration first — with whatever migration tooling the project uses (in projects scaffolded
here: `uv run ./db_migrate.py --create "..."` → write the SQL by hand → update `models.py` to match).
Both, always: a fast test layer that builds its schema from the models stays green with a missing
migration, which then only explodes at the e2e layer — or in production.

The smallest change that satisfies the phase and can stand alone. Follow the spec — if reality
contradicts it (the spec asks for something impossible, or a better design becomes obvious), **stop and
say so**. Update the spec, get it re-approved, then continue. Silently deviating from the spec destroys
the only contract you have.

Comments explain **why**, never what.

## 2. Write the tests

Tests come from the **acceptance criteria** — each one becomes at least one test. With AC tracking on,
the test cites its AC in a comment or docstring as `NNN-AC3`, or `<prefix>-NNN-AC3` when the spec
header has an `**AC prefix**` line, say `ACME-027-AC3`. Then go past them:

- The happy path (one test, quickly written, weakly informative).
- **The edges — this is where the value is**: empty input, missing/null fields, no permission, no
  results, boundary values, duplicate submissions, the dependency being down, concurrent access.
- The error paths: assert the status code *and* the body shape, not just "it didn't crash".

A test that cannot fail is not a test. If deleting the implementation still leaves it green, it is
decoration — rewrite it.

## 3. Run them

```bash
make test          # or: pytest / pnpm test — whatever the project defines
pre-commit run --all-files
```

Everything green before review. A review of broken code wastes the review.

**Every gate the project defines must be run, and must pass.** If a test command is declared, it runs. If
a pre-commit config exists, it runs. Neither is conditional on your judgement of the change's size or
risk — that judgement is exactly what is wrong when a gate would have caught you. If the project declares
*no* test command or *no* lint gate, say so explicitly in your report: an unstated absence is
indistinguishable from a skip.

**A `Dockerfile` in the tree is a gate too**: `make docker-build` (or `docker build .`) must pass
before review and again before commit — an image that no longer builds is an outage, not a bug.
Docker unavailable on this host → report the gate as skipped, by name, never silently.

**Judge on the output, not the exit status** — an aggregate target can exit 0 over an inner failure;
when they disagree, the report wins and the gate itself is a defect to fix (details: smart-commit step 4).

Pre-commit outcomes: auto-fixed files → re-read and re-stage. Real failure → fix the root cause. Hook
broken upstream → stop and ask. **Never** `--no-verify` or `SKIP=` without explicit per-turn permission
from the user.

## 4. Review — `my-review`

Dispatch `my-review` as below.

<!-- include: skills/iterative-review/SKILL.md#fresh-review -->
**Each review round runs in a fresh agent.** Spawn one foreground `Agent` (general-purpose, no
`isolation`: a `remote` fork uploads the tree, a `worktree` one reviews HEAD without the uncommitted
work) per round; never message an earlier reviewer. Prompt contract and backgrounding caveat:
`skills/swarm-review/SKILL.md` ("Spawn the swarm"); delivery = the `Agent` tool result or a
message carrying the report, nothing else. The prompt states:

- invoke the review skill this skill names via the Skill tool, on behalf of this skill: no
  fix-scope menu, no self-grade;
- the absolute path of the tree under review (the worktree, if any), used as an absolute path or
  `-C <tree>` on every command: a subagent's cwd resets between Bash calls; every command runs
  there except the auto-fixing gates below, and the `Reviewed-tree:` digest is stamped from that
  tree;
- the base ref, plus the spec, phase and AC ids when there are some;
- the project profile in one line: what it is, who uses it, its real threat model;
- from round 2: the scope is the earlier fixes' hunks and their callers only. Verify each fix holds
  and hunt for what it introduced. Pass the `Accept` and `Log` waivers with their reasons, re-raised
  only on new evidence;
- edit nothing in that tree, auto-fixing gates (pre-commit, formatters) included: run them in a
  throwaway worktree;
- return the report verbatim, closed with the `Reviewed-tree:` line, stamped by the reviewer with
  the command from `skills/my-review/SKILL.md` ("Output") when the review skill
  did not.

On return, recompute the `Reviewed-tree:` line in the intended tree and require equality. A
mismatch, no report, or no `Reviewed-tree:` line → re-dispatch once with the path restated, never
triage; again → review inline and say so. Print the returned report in full, unmodified; the user
does not see agent output. The fix decision stays here.

- Run a new round only after a Critical or High fix in code. Re-read any other post-review edit
  inline (a non-C/H fix, a doc fix, a logged-deviation line), no fresh agent: print its diff, run
  the tests covering it, cite the command and result, restamp `Reviewed-tree:`.
- Cap: three fresh-agent rounds per change under review (one slice in implement-loop, the whole
  change elsewhere). Re-reviews of its fixes count against the three; inline re-reads do not.
- A fix that would reverse an earlier round's fix is a design disagreement: stop and surface it.
- Cap reached with a Critical/High open: no commit, the user decides. Otherwise the including skill
  takes the remaining findings, fixed, logged or waived per its own rules.

Sweep dead
reviewers' worktrees after each round, selection command in `skills/my-review/SKILL.md` ("The
evidence bar"). No `Agent` tool in this harness → review inline and say so.
<!-- /include -->

## 5. Fix findings per triage — no silent skips

Every finding gets one of exactly three outcomes, decided by `skills/my-review/SKILL.md` ("Triage — what gets fixed"):

- **Fixed** — every Critical and High (`doc-fact` included), and the Medium/Low tagged `bug` or `security`: at the root cause, with the edge cases real use reaches, not just the line the reviewer pointed at.
- **Logged** — the Medium/Low tagged `doc-form`, `exotic`, `speculative`, `style` or `test`: one line where Triage says, no fix.
- **Waived** — explicitly, in writing, with the reason, surfaced to the user. Never silently.

"I'll do it later" is not an outcome. A finding you skip is a finding you ship.

**A fix ships with the test that fails without it.** Write the fix, then *delete it* and watch the test
go red (every `bug` and `security` fix; a doc or comment fix needs no test). If it stays green, you have written decoration and the bug will come back.

**Fix the class, not the instance, when you can.** Reviews grade fixes `deco`/`inst`/`class` (`deco` = a
promise, "keep these in sync"; `inst` = repairs this occurrence; `class` = makes the defect
*un-shippable* — a test, a lint rule, a CI gate, a type, a deleted duplicate). A `deco` is not a fix; it
is the bug with better manners. Prefer the `class` fix. If you settle for the `inst`, say so out loud
and name what the `class` fix would have cost.

## 6. Review again — `my-review`

Re-run it on the fixed tree, dispatched as in step 4, when a Critical or High fix touched code: fixes
introduce their own bugs. Other fixes are re-read inline (step-4 block). Repeat 5 → 6 until no Critical/High is
open and every Medium/Low is fixed (re-read inline), logged or waived, within the step-4 round cap.

## 7. Risky feature → `swarm-review`

Run `swarm-review` when the feature is risky: multiple layers (DB + API + UI), auth/permissions,
money or personal data. Size alone is not a trigger. For personal data, ask the owner first what
must be clean (the deliverable only, or also the history and intermediate files) and review against
that. Then **go back to step 5**: fix, log or waive every finding.

**Always** swarm-review — regardless of size — when the change touches any of: a migration, the DB
engine/session wiring or pool/timeout settings, a health/readiness probe, graceful-shutdown/lifespan
wiring, an outbound HTTP call, authentication, or **personal data**. These are the
changes whose failure mode is an outage rather than a bug, and they are usually small enough to feel
safe.

Rule of thumb otherwise: if you hesitate about whether a failure would be an outage or a data leak, it is risky.

## 8. Tests + coverage

```bash
make test          # fast layer — must be green
make test-e2e      # real database — before the merge request, not after (where the target exists)
make coverage      # enforced floors: backend --cov-fail-under, frontend vitest thresholds
make docker-build  # when a Dockerfile exists — the image must build before the commit
```

(Targets per the project's own Makefile — run what it defines; a missing gate is reported, not skipped.)

Coverage is a **floor, not a target**, and the floor is a **ratchet**: `make coverage` fails below it,
and when coverage sits comfortably above it you **raise the floor in the same commit**. That is what
turns "coverage must not decrease" into a mechanical fact instead of a promise nobody can check — an
unenforced number is a decoration.

Never lower a floor to turn a red build green. New code arrives with its tests. Gaming the number
(asserting nothing, testing getters) is worse than a low number, because it lies.

The phase's **DoD from the spec** is now checked explicitly — state it, and say whether it is met. Not
met → back to step 1. With AC tracking on, for each AC under the phase's **Covers** that is not struck
through, run `grep -rE '(^|[^A-Za-z0-9_-])NNN-AC3($|[^A-Za-z0-9_])'` on the test files, with
the prefix when the spec has one. Keep the pattern: `grep -w` matches `ACME-NNN-AC3` too. No test
citing it → back to step 2.

## 9. Commit — `smart-commit`

Run `smart-commit` (branch + Conventional Commit + gated push). Stage files by name; never stage-all.
No AI/assistant attribution anywhere in the message.

## 10. Next phase, then close

Repeat for each phase. When all phases are done:

- Tick the acceptance criteria that are not struck through, set `Status: shipped`, update
  `specs/README.md`.
- Update `docs/` if the architecture or data model actually changed.
- Prepare the MR/PR. **Merging is the human's call** — machine self-review is signal, not merge
  authority. Propose the push/MR and wait for the go-ahead.

## Output

Report per phase: what was built, tests added, the ACs covered when AC tracking is on, review rounds
and what they found, the coverage delta, the DoD verdict, and the commit. List every waived finding
explicitly — the user decides whether a waiver is acceptable, not you.

Self-grade the phase per the block below. The process letter covers the phase's whole record —
the review rounds included, not just the state the last commit left behind.

<!-- include: skills/my-review/SKILL.md#self-grade -->
## Self-grade — close the cycle with two letters

Grade only once fixes have landed, and only for the cycle you own — invoked by another skill, hand
your inputs back ungraded and let the caller grade. Two axes, never collapsed into one letter:

- **Result** — the artifact: what is provably closed, what stays open. Cite the gate output, not an
  impression.
- **Process** — the record that produced it. Anchor it in the table; `+`/`-` nuance a band, they
  never round up into the next one.

| Letter | Process anchor |
|---|---|
| **A** | no round introduced a defect; what shipped was right when it was written |
| **B** | a gate, a lens or the user caught once what care missed |
| **C** | several rescue rounds — the fixes were the least reliable code in the branch |
| **D** | a guard written here validated nothing, or unverified work was presented as verified |
| **F** | the defect reached production or the user, and they are the ones who found it |

A defect a fix introduced counts against the process letter.

**One mandatory line: what the machinery caught that I did not** — the finding and its catcher (a
lens, a re-run, a question the user asked). `Nothing` is valid only when no round produced a new
defect.

Grade the record, not the last diff.
<!-- /include -->
