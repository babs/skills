---
name: iterative-review
description: Iterate review + fix rounds on changed code until the tree is clean. Use before committing when changes are substantial or risky and a single pass isn't enough — when the user says "iterative review", "review until clean", "loop review and fix", or wants findings fixed and re-reviewed automatically. One of the accepted pre-commit reviews alongside /my-review and /swarm-review (prefer these when installed, otherwise an equivalent review skill), ahead of /smart-commit or an equivalent commit flow.
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent, Skill, AskUserQuestion
version: "1.9.0"
---

## Task

Assess the current state with a review skill, fix the findings, re-assess, repeat until clean.

Default review skill: `/my-review`. If that is not available, fall back in order to `/review`, `/security-review`, or whatever review-style skill the user specifies.

**Language-agnostic.** Examples below are Go; substitute the project's toolchain (`pytest`, `cargo test`, `npm test`, `tflint`, `shellcheck`, …).

## Do not stop at the review

The review report is **input to step 2, not the deliverable** — printing findings and stopping is the
one failure this skill exists to prevent. Triage and fix in the same turn, without asking for
confirmation. The tell that you have slipped: you have printed the report and are reaching for the
end of the turn, or waiting for the user to react to findings. The only legitimate end-of-turn states:

1. An exit condition below is met (Empty / Iteration cap / Oscillation), or
2. The user interrupted with a course-correction, or
3. A gate failure needs a question to resolve (escalate explicitly — don't go silent).

## Loop

For each round (max 3; round 2+ only after a Critical/High fix in code, see the block below):

1. **Assess** — invoke the review skill per the dispatch below. Capture every finding, then keep going in the same turn: triage (step 2), display the table (step 3), fix (step 4).
2. **Triage** each finding into exactly one bucket, by its category (`skills/my-review/SKILL.md` ("Triage — what gets fixed")):
   - **Fix** — Critical/High (`doc-fact` included); Medium/Low tagged `bug` or `security`; any style failure that blocks the lint/test gate.
   - **Log** — Medium/Low tagged `doc-form`, `exotic`, `speculative`, `style` or `test` that does not block the gate. One line where Triage says; not fixed, not re-raised without new evidence.
   - **Accept** — the finding is a trade-off whose cost is acceptable (e.g., a counter that does not persist across restarts). Record *why* in the triage table and the commit message; add a code comment only when it states a constraint the code cannot show.
   - **Escalate** — the finding touches a design decision or extends scope beyond the original change. Surface to the user; do not silently expand scope.
3. **Display the triage table, then proceed straight to Fix without waiting for approval:**

   | Finding | Bucket | Fix / Comment / Reason |
   |---|---|---|
   | ... | Fix / Log / Accept / Escalate | ... |

   The table is informational — the user can follow along and interrupt; do not pause for confirmation. If they interject, adjust the table and continue.
4. **Fix** the items in the Fix bucket only. Keep diffs minimal. Do not refactor adjacent code.
5. **Gate** — before re-assessing, all of the following must pass on the changed code. The commands below are examples; pick the project's equivalent:
   - build — e.g., `go build ./...`, `cargo build`, `npm run build`, `python -m compileall`, `terraform validate`
   - static analysis — e.g., `go vet ./...`, `mypy`, `ruff check`, `tsc --noEmit`, `cargo clippy`
   - unit / integration tests covering the changed files — e.g., `go test ./pkg/...`, `pytest tests/test_x.py`; the full suite (browser and e2e included) runs once, before handing back, not every round
   - concurrency / stress checks where the language supports them — e.g., `go test -race`, `pytest -p xdist`, `cargo test --release`
   - project lint gate — `pre-commit run --all-files` if `.pre-commit-config.yaml` exists; otherwise the repo's documented lint entrypoint (`make lint`, `npm run lint`, …)
   - doc-alignment check — spot-check that any README / spec / examples touched by the change still match the code (a stale curl example in README is a lint-equivalent gate failure).

   If any gate fails, stay in the Fix step and resolve before re-assessing.
6. **Re-assess** — next round, dispatched per the block below.

<!-- block: fresh-review -->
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
<!-- /block -->

## Exit conditions

Stop when **any** of these holds:

- **Empty** — no Critical or High findings remain, the gate is green, and remaining Medium/Low findings are Log or Accept items (recorded in the triage table).
- **Iteration cap** — 3 rounds completed. Summarize remaining findings with triage buckets and hand back to the user with "escalation needed".
- **Oscillation detected** — see below.

## Oscillation defense

Fresh reviewers know earlier rounds only through their prompt and can still flip-flop a finding ("add X" → next round "remove X"). Guard against this:

- Keep a short mental log of what was changed each round (one line per fix).
- Before applying a re-fix, check the log: if the change would *reverse* a prior fix, the finding is a design disagreement between reviewer and implementer. **Stop the loop and surface it to the user**; do not oscillate.
- Avoid tunnel vision. Gain altitude when re-assessing — ask "does this finding make sense in the whole design?" not just "does the local code match the reviewer's taste?".

## Scope discipline

- Scope is the **whole feature** — `<merge-base>...HEAD` plus uncommitted work — not merely this round's diff, and not the whole repository. Round 2+: the earlier fixes' hunks and their callers only (block above).
- Pre-existing lint/test problems in files you did not touch: note them and skip, unless they block the green-gate. If they block, suppress via config (with a comment naming what the suppression covers) rather than expanding the diff.
- Do not introduce new features, refactors, or abstractions that were not flagged by the review.
- Documentation updates count as in-scope when the change alters behavior the doc describes. Out-of-scope doc drift (unrelated stale sections) should be noted to the user, not silently fixed.

## Commit policy

- **Do not commit between rounds** unless the user explicitly says so.
- Hand back a clean working tree with all staged/unstaged changes visible to the user for review.
- If a pre-commit hook suppression is added, flag it in the round summary so the user can audit.

## Round summary (delivered at end of each round, after Gate passes)

Closing recap with the same table shape as the pre-Fix display, plus the outcome of each Fix row (what landed) and the gate result:

| Finding | Bucket | Outcome |
|---|---|---|
| ... | Fix / Log / Accept / Escalate | diff / logged where / comment / escalated note |

Plus the base ref the scope was resolved against, the gate result (green / which check failed) and a one-line note on whether oscillation was detected and how it was handled.

<!-- include: skills/my-review/SKILL.md#review-doctrine -->
## Scope on a feature branch — the diff is the entry point, not the boundary

On a feature branch the unit of review is the **feature**, not the diff in front of you: resolve the
base (`git merge-base <base> HEAD`, `<base>` = first existing of `origin/develop`, `origin/trunk`,
`origin/main`, `origin/master`), read `<base>...HEAD` plus uncommitted work as one unit, and cite the
base ref in the report.

- Defects an earlier commit of the branch introduced are in scope, even when today's diff does not
  touch them.
- Judge every fix against the whole feature: repairing the newest hunk while an earlier commit keeps
  the same broken shape is an `inst` fix where one feature-wide `class` fix exists.
- The feature is the boundary — unrelated pre-existing repo debt stays out.
- Exception: a re-review round (round 2+) covers the earlier fixes' hunks and their callers only.

## Triage — what gets fixed, what gets logged

Tag every finding with one category. The category, not the severity, decides Medium and Low:

| Category | What it is | Medium / Low |
|---|---|---|
| `bug` | wrong behaviour, or unacceptable cost (latency, memory, leaks), on a path real use reaches; a test that passes when the code is broken | fix |
| `doc-fact` | doc, spec or comment that states something false about the code | never below High |
| `security` | defect inside the project's real threat model | fix |
| `doc-form` | doc that is correct but incomplete, or could be worded better | log |
| `exotic` | needs input or timing no real user or realistic attacker produces; security outside the threat model | log |
| `speculative` | no defect today, a possible one later | log |
| `style` | naming, duplication, taste refactor | log |
| `test` | extra coverage or test hardening with no defect behind it | log |

- Code = any file a tool or an agent executes (source, config, CI, prompts, `SKILL.md`, rules); doc = text
  nothing executes. "A fix in code" means the fix touched code.
- Critical and High are always fixed. Only `bug`, `doc-fact` and `security` may be rated High or
  Critical; a logged category is Medium at most.
- The fixer may move a `bug`, `doc-fact` or `security` finding to a logged category only with
  evidence (`file:line` or command output), recorded next to the original category; a contested
  Critical/High goes to the user.
- Log = one line where the user's or project's instructions say, else the spec's "Logged deviations" section, else `docs/deviations.md`, so the owner sees it at merge time. Pure cosmetics: drop it.
- A `doc-fact` rated below High is raised to High before triage.
- Unsure between `bug` and `exotic`? Name the real user or attacker who triggers it. None: `exotic`.
- A logged finding from an earlier round does not come back without new evidence.

## The evidence bar — reading is not verification

A Critical or High finding must carry **evidence you produced**, not an argument you constructed:

- The command you ran and the output you saw. `curl` it, `pytest` it, `docker build` it, `issubclass()`
  it, `psql` it.
- If the defect is in code that can be executed, **execute it**. Scaffold a throwaway project if that is
  what it takes; it costs minutes.
- **Break it on purpose**: delete the fix and confirm the test goes red; inject the drift and confirm the
  check fails. A guard nobody has bypassed is a guard nobody has tested.
- **Break it in a throwaway worktree, never in the tree under review.** One cut from `HEAD` alone
  silently tests code you are not reviewing: the uncommitted work is missing from it.

  ```bash
  # outside the repo: inside it, every grep -r sees each file twice
  WT="${TMPDIR:-/tmp}/review-wt-$(git rev-parse --short HEAD)-$$"
  git worktree add --detach -q "$WT" HEAD
  git diff HEAD --binary | git -C "$WT" apply   # without --binary, one changed binary file kills the patch
  git ls-files --others --exclude-standard -z |
    while IFS= read -r -d '' f; do mkdir -p "$WT/$(dirname "$f")"; cp "$f" "$WT/$f"; done
  # … break it there, then:
  git worktree remove --force "$WT"
  ```

  Collect what a dead run left. Removing worktrees is the only destructive step here, so remove
  exactly what this prints, and nothing else. Every other worktree carries someone's work.

  ```bash
  git worktree list --porcelain | awk '/^worktree /{p=$2} /^detached$/{if (p ~ /\/review-wt-/) print p}'
  ```

  `git worktree prune` drops registrations whose directory is already gone, nothing else.
- Cannot run it? Say `[unverified]` in the finding. That is honest and useful. Silently implying you ran
  it is neither.

Findings from reading alone are hypotheses. Ship them as hypotheses.

Measurement hygiene:

- Never run two suites concurrently against a shared resource (database, index, cache, fixture
  server). A figure from a contaminated run is not a measurement: say so and redo it.
- A red test is not a finding until it has been replayed on the base resolved above, under the same
  conditions. Report it as pre-existing or as a regression, never as bare "failing".

## The fix bar — do not propose decoration

Every fix you propose is one of three tiers (plus `log` for a finding Triage logs). Name the tier.

| Tier | What it is | Verdict |
|---|---|---|
| **`deco` — decoration** | A promise: *"keep them in sync"*, *"remember to"*, *"document that"*, *"be careful"*, *"reviewers should check"* | **Never propose alone.** It is the bug wearing a hat |
| **`inst` — instance fix** | Repairs this occurrence | Acceptable when no `class` fix exists, or it costs more than the bug |
| **`class` — class fix** | Makes the defect **un-shippable**: a test that fails without it, a lint rule, a CI gate, a type, a schema, an invariant, a deleted duplicate | **Prefer this whenever it exists and is cheap** |

If you propose `inst` where a `class` fix exists, **say so explicitly and justify it** — name its cost and
why it is not worth paying today. Let the human overrule you. Quietly choosing the cheap path and
presenting it as the fix is the failure this bar exists to prevent.

**The tells of a `deco` masquerading as a fix**: it adds words to a document and changes no behaviour; it
relies on a future human remembering; it would not have caught the bug that just happened. Ask of every
fix: *"if this had been in place last week, would the defect have been impossible — or merely
discouraged?"*

## Comments: constraint, not justification

A comment that justifies a choice belongs in the commit message — that is where history is queried. A
comment in the file states a constraint a reader cannot derive from the code (`COPY *.py does NOT match
run-*.sh`, `chown before USER or the writable dir breaks`). Flag both directions: rationale parked in the
file, and an undocumented gotcha. Density is part of it — one line unless the constraint needs two; a
six-line comment wall over a two-line change is a finding, and so is a comment that paraphrases the
statement below it.
<!-- /include -->

At loop exit, stamp the tree the clean state describes, so `smart-commit`'s step-4b gate can tell this
review from one that predates later edits.

<!-- include: skills/my-review/SKILL.md#reviewed-tree -->
**Stamp what was reviewed.** End the report with the digest of the exact tree the findings describe:

```bash
echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
```

Untracked files are folded in deliberately: `git diff HEAD` alone does not see them, so a new module
or a new test added after the review would leave the digest unchanged and pass the gate unreviewed —
and new files are most of what a feature adds.

Print the line verbatim. `smart-commit` recomputes it before committing, so a review followed by more
edits stops being mistakable for a review of what ships. Re-emit it after applying a fix scope: the
tree moved, so the old digest is stale by construction.
<!-- /include -->

At **loop exit** — not per round — the self-grade below closes the loop. The record it grades is the whole
loop: every round that introduced a defect counts against the process letter, including rounds whose
damage a later round repaired. An exit with nothing landed reports the escalation instead — no grade.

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
