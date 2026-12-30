---
name: my-review
description: Use before committing feature work for a single-pass code review ("review this", "review my changes", "check the diff"), ahead of /smart-commit. Prefer /iterative-review for multi-round fixes or /swarm-review for risk-sensitive changes.
# Bash + Write unrestricted: the evidence bar demands execution (run tests, build, throwaway worktree).
# Write is for scratch files only; never modify the tree under review.
allowed-tools: Bash, Write, Read, Grep, Glob, WebSearch, WebFetch
version: "1.13.0"
---

## Context

Review for real production use (under load for services, owner's machine for local tools, browser for static pages) against the project's actual threat model and users. If the brief omits threat model, users, or `Intent` (the original problem from the request, spec, or commits), state your reading in one line at the top of the report. Consider impact on surrounding code, not just the diff in isolation; prioritize by real risk.

## Task

Review all changes across these axes:

- **Functionality & logic**: matches requirement, handles unhappy paths, boundaries, and error flows.
- **Resiliency**: partial failure, retry/backoff, timeouts, idempotency, races/concurrency, blast radius. Any shared state flipped (static, module global, thread-local, singleton, ambient context) must be saved and restored, never forced.
- **Security**: input validation, authn/authz, injection (SQL/NoSQL/cmd/template), SSRF, insecure deserialization, secrets in code/logs, crypto, rate limiting, touched CVEs. Anchor findings to OWASP Top 10 / API Top 10, ASVS, and CWE IDs. Every externally settable debug/trace/feature toggle (query, cookie, header, env, CLI flag, remote config) is an access-control check: who can set it and what does it unlock?
- **Performance**: N+1 queries, complexity, resource cleanup on failure paths.
- **Coherence & readability**: per-file consistency (one logging, error, and naming pattern; check untouched sibling lines), low cognitive load, ecosystem idioms and `CLAUDE.md` rules. Check online when time-sensitive or uncertain.
- **Documentation**: verify docs, specs, and comments against real code/behaviour. A false or misleading claim (`doc-fact`) is **High minimum**; correct but incomplete/awkward text is Medium or Low (`doc-form`). When in scope, both are always fixed, never logged.
- **Tests, coverage & hooks**: run the project's test suite, coverage, and pre-commit/lint gates if defined; replay any failure on the base per the evidence bar and report regressions as findings. Check test quality against `${CLAUDE_PLUGIN_ROOT}/rules/testing.md` (if unresolved, `../../rules/testing.md` relative to this skill's directory) when present (flag mirror assertions, change detectors, mock-only assertions, partial mock stubs, and test-only prod methods).

## Scope on a feature branch

Review the **feature**, not only the newest diff: resolve base via `git merge-base <base> HEAD` (first existing of `origin/develop`, `origin/trunk`, `origin/main`, `origin/master`), read `<base>...HEAD` plus uncommitted work as one unit, and cite the base ref.

- Earlier commits on the branch are in scope; unrelated pre-existing repo debt stays out.
- Judge fixes feature-wide: fixing only the newest hunk when an earlier commit keeps the same broken shape is `inst` where a `class` fix exists.
- **Review-fix exception**: when reviewing fixes made in response to PR/MR or external review comments, base is `<pre-fix-sha>` = the last reviewed commit (the PR's `headSha` at review time, not a later unreviewed push, and never `merge-base <default-branch> HEAD`; if the branch was rebased since the review, use the rewritten counterpart of that commit via `git range-diff` only when every pair up to it is `=`, otherwise this exception does not apply and you review as a feature). Scope is strictly the fix diff (`<pre-fix-sha>..working tree`), its direct callers and callees, and verifying each accepted review item is resolved without regression; earlier already-reviewed branch commits stay out of scope unless broken by the fix.
- **Re-review exception**: a re-review that knows the earlier fixes (from its brief or this session) covers only those hunks, any other change since that review, their callers, and their callees.

## Invariant audit

When the diff removes, narrows, tightens, or replaces a behaviour other code relies on (retry, rescan, fallback, lock, fencing, validation, ordering, a refusal turned into a wait):

- State the old guarantee and the new assumption.
- Grep the whole repo, not the diff, for paths that break the new assumption: sibling callers, swallowed errors (`.catch(() => null)`, `except: pass`), writes that bypass the wrapper or observer.
- **Causal bar**: a pre-existing path is a finding on this diff **only if this diff breaks or worsens it** (holds on base, fails here, including newly reaching or relying on a broken callee) or the brief's `Intent` explicitly covers it; a sibling path already broken or unguarded on base that this diff does not worsen and `Intent` does not cover is pre-existing debt (see Triage).
- Fill the template's `Invariants` line; `none` only when nothing in the diff matches.

For every new guard or fix, in the diff or proposed:

- Check the mirror case (B failing is handled: what if B succeeds?).
- Name the nominal or concurrent flow the guard itself blocks (single retry under continuous writes).

## Call trace

Only when the brief asks for it: for each function whose behaviour changes, trace calls both ways, into code outside the diff: does every caller still hold under the new contract (return, errors, timing, ordering), and does every callee guarantee what the new code assumes (errors surfaced, atomicity, idempotency)? A break outside the diff is a finding only when this diff causes or worsens it (holds on base, breaks here, including newly reaching or relying on a broken callee) or `Intent` explicitly covers it; a sibling gap already broken on base that this diff does not worsen and `Intent` does not cover stays out of scope (see Triage). List the callers and callees checked.

## Triage

Tag every finding with one category. Category, not severity, decides Medium and Low:

| Category | Meaning | Medium / Low |
|---|---|---|
| `bug` | wrong behaviour or unacceptable cost on a path real use reaches; test that passes on broken code | fix |
| `doc-fact` | doc, spec, or comment stating something false about the code, or worded so a reader infers something false | never below High |
| `security` | defect inside the project's real threat model | fix |
| `doc-form` | correct doc that is incomplete or awkwardly worded | fix |
| `exotic` | requires input/timing no real user or realistic attacker produces; security outside threat model | log |
| `speculative` | no defect today, possible one later | log |
| `style` | naming, duplication, taste refactor | log |
| `test` | extra coverage/hardening with no defect behind it | log |

- **Code** = anything a tool or agent executes (source, config, CI, prompts, `SKILL.md`, rules); **doc** = non-executed text.
- **Causal scope filter (every severity and category)**: any finding that reproduces identically on base, is not worsened by this diff, and sits outside `Intent` is pre-existing debt (**log / out of scope**, never a blocking `Fix`). Report any pre-existing `security` finding to the user only, never in a tracked log or PR text.
- In-scope Critical and High are always fixed. Only `bug`, `doc-fact`, and `security` may be High or Critical; the others are Medium at most. Any `doc-fact` below High is raised to High before triage.
- Reclassifying `bug`/`doc-fact`/`security` to `doc-form`, or any of the four to a logged category, requires evidence (`file:line` or command output) recorded next to the original category; a contested Critical/High goes to the user.
- **Log** = one line where user/project instructions say, else the spec's "Logged deviations" section, else `docs/deviations.md`. Drop pure code cosmetics, never doc findings.
- Unsure between `bug` and `exotic`? Name the real user or attacker who triggers it; none means `exotic`.
- Never re-raise a previously logged finding without new evidence.

## The evidence bar

Every Critical or High finding must carry **produced evidence**, not argument:

- Run the command and quote its output (`curl`, `pytest`, `docker build`, `psql`). Execute executable defects; scaffold a throwaway if needed.
- **Break guards on purpose** (delete fix -> test goes red; inject drift -> check fails) in a **throwaway worktree**, never in the reviewed tree. Include uncommitted work:

  ```bash
  # outside the repo so grep -r does not see files twice
  WT="${TMPDIR:-/tmp}/review-wt-$(git rev-parse --short HEAD)-$$"
  git worktree add --detach -q "$WT" HEAD
  git diff HEAD --binary | git -C "$WT" apply
  git ls-files --others --exclude-standard -z |
    while IFS= read -r -d '' f; do mkdir -p "$WT/$(dirname "$f")"; cp "$f" "$WT/$f"; done
  # break it there, then:
  git worktree remove --force "$WT"
  ```

  Dispatched by another skill: remove only your own worktree. Otherwise sweep leftover review worktrees (remove ONLY what this prints):

  ```bash
  git worktree list --porcelain | awk '/^worktree /{p=$2} /^detached$/{if (p ~ /\/review-wt-/) print p}'
  ```

- Cannot execute? Mark `[unverified]`. Reading-only findings are hypotheses; ship them as such.
- Never run two suites concurrently against a shared resource (DB, index, cache, fixture server). Replay red tests on the resolved base before reporting; label pre-existing vs regression.

## The fix bar

Name the fix tier for every finding (plus `log` for Triage-logged items):

| Tier | Meaning | Rule |
|---|---|---|
| `deco` | A promise ("keep in sync", "remember to", "document that") changing no behaviour | Never propose alone; find `inst`/`class` or drop |
| `inst` | Repairs this occurrence (a doc edit closing a `doc-fact`/`doc-form` included) | OK only if no cheap `class` fix exists; if one exists, name it and justify skipping it |
| `class` | Makes the defect un-shippable (test, lint rule, CI gate, type, schema, invariant, deleted duplicate) | Prefer whenever cheap |

Before writing a fix, run the guard checks of `skills/my-review/SKILL.md` ("Invariant audit") on it.

## Comments: constraint, not justification

Comments state constraints a reader cannot derive from code (`COPY *.py does NOT match run-*.sh`), 1 line (2 max); choice rationale belongs in commit messages. Flag both rationale walls/paraphrasing comments and undocumented gotchas.

## Output

Read [template.md](template.md) and print the report **in full, verbatim in message text** (same sections, headings, `C1/H1/M1/L1` IDs; empty sections say `None.`). Never hide it in a tool call or collapse it into the menu.

<!-- block: reviewed-tree -->
**Stamp the reviewed tree** (includes untracked files; recomputed by `smart-commit` step 4b; re-emit after any fix):

```bash
echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
```
<!-- /block -->

- Every finding names its category, fix, and tier (concrete file + change; for logged items use `log` + target; explicit `Fix: none (trade-off owned: ...)` allowed).
- Be word-scarce: one sentence per defect, one line per fix, command + output as evidence, no preamble or diff recap.

## Fix scope

After printing the full report, do **not** start fixing. Append a plain-text numbered menu in the same message (drop empty/duplicate options; skip menu if nothing actionable or if scope is already set by user/CLAUDE.md/project notes):

1. **Triage** (default): In-scope Critical/High (`doc-fact` included) + in-scope Medium/Low `bug`/`security`/`doc-form`; log the rest (`skills/my-review/SKILL.md` ("Triage")).
2. **Fix everything**: Critical through Low.
3. **Critical + High + Medium**.
4. **Critical + High**.
5. **AI-proposed scope**: explicit finding IDs across severities, approved before editing.
6. **Something else**: subset by ID, severity, or "none".

**When invoked by another skill/loop** (`iterative-review`, `ship-feature`, `implement-loop`, or any caller whose flow acts on findings by design, e.g. `land-and-release`, `council-review`): print the full report, **skip the menu, and hand back**.

Apply only the selected scope; log deferred items per Triage. Re-read applied fixes before closing (fix hunks only): any post-review edit other than a Critical/High fix in code (including doc fixes and logged deviations) is re-read inline (diff, covering tests + result, fresh `Reviewed-tree:`). Close with Self-grade once fixes land (ungraded if nothing was applied).

## Self-grade

Grade only once fixes land and only for the cycle you own (invoked by another skill: hand back ungraded). Two separate letters:

- **Result**: what is provably closed vs open (cite gate output).
- **Process**: anchor in the table (`+`/`-` nuance a band, never round up); defects introduced by fixes count against it.

| Letter | Process anchor |
|---|---|
| **A** | no round introduced a defect; shipped right first time |
| **B** | a gate, lens, or user caught once what care missed |
| **C** | several rescue rounds; fixes were least reliable code |
| **D** | a guard validated nothing, or unverified work was called verified |
| **F** | defect reached production or the user found it |

Mandatory line: **What the machinery caught that I did not** (finding + catcher; `Nothing` only if no round found a new defect). Grade the whole record, not the last diff.
