---
name: my-review
description: Thorough review of all project changes. Use BEFORE committing feature work — when an implementation is complete and changes are about to be committed, or when the user says "review this", "review my changes", "check the diff". Feature work must pass a review before committing — prefer this, /iterative-review, or /swarm-review when installed, otherwise an equivalent review skill; then commit via /smart-commit when installed, or an equivalent flow.
# Bash + Write unrestricted: the evidence bar below DEMANDS execution (run the suite, build the
# image, scaffold a throwaway) — a review skill that can only read ships hypotheses. Write is for
# scratch files; the review itself must not modify the tree under review.
allowed-tools: Bash, Write, Read, Grep, Glob, WebSearch, WebFetch
version: "1.9.0"
---

## Context

Review the changes taking into consideration maintainability, security, resilience and performance. Seek and surface issues, search for unhappy paths problems (inc. but not limited to race conditions). Never hiding issues or caveats and never taking shortcut for easiness/laziness. Tend to operational excellence and reduced risks.

Review as if this code will run where it really runs, at 3 AM with no one awake to fix it: production under heavy load for a service, the owner's machine for a local tool, a visitor's browser for a static page. Consider the impact on surrounding code, not just the diff in isolation. Prioritize findings by actual risk -- don't flood with style nits when there are logic bugs.

Judge against the project's real threat model and real users. If the brief omits them, state your reading in one line at the top of the report. An edge case no real use or realistic attacker reaches is `exotic` (see Triage below).

## Task

**Thoroughly** and **deeply** review all code changes:

- **Functionality**: check the code matches the functional requirement and solves the reason it exists
- **Logic**: Correctness, edge cases, error handling
- **Resiliency**: behaviour under partial failure — retry/backoff, timeouts, idempotency, graceful degradation, races and concurrency, blast radius of a failure. Shared state a function flips — class static, module-level variable, thread local, singleton field, ambient context — must be saved and restored by whoever flips it, never forced
- **Security**: Input validation, injection risks, auth/authz. Anchor findings to recognised standards where they apply — OWASP Top 10 (web) / OWASP API Security Top 10 (APIs), OWASP ASVS for verification depth, and CWE IDs for precise classification. Cover the usual suspects: injection (SQL/NoSQL/command/template), broken access control, SSRF, insecure deserialization, secrets in code or logs, weak/misused crypto, missing rate limiting, and vulnerable dependencies (CVEs) touched by the change. Every debug, trace or feature toggle whose value comes from outside the process — query string, cookie, request header, environment variable, CLI flag, remote config — is an access-control question: who can set it, and what does it unlock (log volume, request and response bodies, PII, a privileged code path)?
- **Performance**: N+1 queries, complexity, resource cleanup — including on the paths that fail
- **Coherence**: Naming, patterns, architecture alignment — judged per file, not per hunk: after the change, one way of logging, one way of raising and handling errors, one naming scheme. The finding is usually in the lines the diff left untouched
- **Readability**: keep the cognitive load low, go simple but not naive
- **Language idiomacy**: check it's coherent with the ecosystem and the general instruction from CLAUDE.md
- **Check online**: in case of doubt or time inconsistency check online.
- **Documentation**: verify docs, specs and comments against actual code and behaviour (endpoints, config, usage examples, CLI flags). A false statement (`doc-fact`) is **High at minimum, never lower**. Correct text that is incomplete or awkwardly worded is not false: Low, `doc-form`.
- **Test and codecov**: if defined in the project, run the test suite and coverage, analyse/complete tests and code cov focussing on functional code; report every failure, replayed on the base per the evidence bar, as a finding
- **Pre-commit hooks**: if the project defines pre-commit hooks (or equivalent lint/format gates), run them on the changes and report any failure as a finding

<!-- block: review-doctrine -->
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
<!-- /block -->

## Output

**Read [template.md](template.md) and print the report in exactly that format** — same sections, same
order, same heading text, same `C1/H1/M1/L1` IDs. Sections with nothing to report keep their heading
and say `None.`

**The report is the deliverable: print it in full, as message text, before anything else** — never only
inside a tool call, never condensed into the menu. Then move to the fix-scope step below.

<!-- block: reviewed-tree -->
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
<!-- /block -->

**Every finding names its category, its fix and its tier.** For a Medium/Low logged per Triage
above, use tier `log` and name the log target on the fix line. A defect without a proposed change is half a review: the
reader has to re-derive the remedy you already worked out. One line, concrete enough to act on — the
file and the change, not "improve error handling". Two explicit exceptions: a trade-off you consciously
own (`Fix: none — trade-off owned: …`) and an `inst` you chose over an existing `class` fix (name it
and its cost, per the fix bar). A finding whose only fix is `deco` is not a finding — find the
`inst`/`class` or drop it.

**Be word-scarce.**

- One sentence per defect, one line per fix. Evidence is the command and its output, not how you found it.
- No preamble, no diff recap, no paragraph defending a severity. Style nits only when they change meaning.
- Cut any sentence whose deletion loses no fact, caveat or risk — never one that does.

## Fix scope — offer after the review

Once the review is printed **in full**, do **not** start fixing. In the same message, right after
the report, ask the user how far down the severity ladder to go — as a plain-text numbered list, so
the choice is explicit and the report stays visible:

1. **Triage** — every Critical and High (`doc-fact` included), plus the Medium/Low tagged `bug` or `security`; log the rest (`skills/my-review/SKILL.md` ("Triage — what gets fixed")). The default.
2. **Fix everything** — from the first Critical to the last Low.
3. **Critical + High + Medium** — leave Lows.
4. **Critical + High** — leave Medium and Low.
5. **AI-proposed scope** — you propose the explicit list of findings worth addressing (by
   ID), cutting across severities on judgement rather than a clean severity band. The user
   approves the list before you fix it.
6. **Something else** — user names a subset (specific finding IDs, a single severity, or "none").

Drop any option that would be redundant or empty — when two options would cover the exact
same findings (e.g. no Lows makes 2 and 3 identical), keep only one. If the review found
nothing actionable, skip the menu entirely and say so. A scope the user already set (in this
thread, in CLAUDE.md or in project notes) is applied without the menu.

**When invoked from another skill or loop** (`iterative-review`, `ship-feature`,
`implement-loop`, or any caller whose flow acts on findings by design): still print the full
report in the mandated format, then **skip the menu and hand back** — the caller already owns
the fix scope, and asking here stalls its loop. The menu is for direct `/my-review` invocations.

Apply exactly the selected scope, nothing beyond it. Findings left out of scope stay in the
printed review as the record of what was consciously waived; under Triage, write the logged ones
where `skills/my-review/SKILL.md` ("Triage — what gets fixed") says.

Re-read the applied fixes under the same bar before closing — they are unreviewed code, and their
scope is the fix hunks, not another feature-wide pass. Any post-review edit other than a Critical/High fix in code
(doc fixes and logged-deviation lines included) is re-read inline, by you: its diff, the tests covering it and their result,
then a fresh `Reviewed-tree:` line.

Once the selected scope is applied, close the turn with the self-grade below. A review that printed
findings and applied nothing is not graded.

<!-- block: self-grade -->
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
<!-- /block -->
