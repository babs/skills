# Contributing

## Add a skill

1. Create `skills/<name>/SKILL.md` with frontmatter:

   ```yaml
   ---
   name: <name>
   description: <when the agent should trigger it — verbs + trigger phrases>
   allowed-tools: <tool allowlist — must cover everything the body instructs; validate-skills enforces presence>
   version: "1.0.0"
   ---
   ```

   `name` and `description` are the only fields skills.sh discovery requires; this repo also
   requires `allowed-tools` (a skill whose body demands tools its allowlist forbids is broken by
   construction — that shipped once).

   **`description:` carries trigger conditions only, never a workflow summary.** Start with
   `Use when...` (or explicit trigger phrases and negative boundaries). Summarizing steps in
   `description` lets a model follow the summary and skip reading the skill body.

2. Body = the instructions the agent follows. Extra assets (templates, scripts)
   live next to `SKILL.md` in the same directory so they travel with the skill.
   Invoke bundled scripts through their interpreter (`bash <dir>/tool.sh`, `python3 <dir>/tool.py`),
   never by bare path: some plugin packagers strip executable bits.
   Note: a single-skill skills.sh install carries only that directory — don't rely
   on sibling top-level dirs like `rules/` unless you target the full plugin
   install (or guard the reference as optional when present).

3. Update the skills table in [README.md](README.md).

4. **Do not touch `.claude-plugin/plugin.json` `version`** in a feature PR — the plugin
   version is set automatically from the release tag (see [Release](#release)). Leaving it
   out of feature PRs avoids cross-PR conflicts on the version line.

## Match directive form to failure mode

Before adding or tightening an instruction in a skill or rule, classify how the agent failed (adapted from [obra/superpowers](https://github.com/obra/superpowers), MIT, notice in `rules/LICENSE-superpowers`):

| Failure mode | Right form | Avoid |
|---|---|---|
| Skips a known rule under pressure (discipline failure) | Explicit prohibition + `Excuse / Reality` table or red-flags list | Soft guidance ("prefer...", "consider...") |
| Follows the rule, wrong output shape (bloated prompt, buried verdict) | Positive recipe or output contract (parts, in order) | "Don't / never" lists (agents negotiate with prohibitions) |
| Omits a required element from an existing output | Required field or slot in the template it fills in | Prose reminders next to the template |
| Behavior depends on a condition | Conditional keyed to an observable predicate ("if X exists, do Y") | Unconditional rule + exemption clauses |

## Rules: the two tiers, and why code lives in them

A rule has:

1. **A standard** (always) — normative bullets. What must be true. Terse.
2. **A reference implementation** (only where it earns its place) — code that has been **executed**,
   not merely written.

`rules/golang.md` is a page of bullets because Go's standard is self-evident. `rules/postgres.md` carries a
verified engine, a drift test and an e2e recipe because each of those was got *wrong* here first — the
lazy-load N+1, the timeout budget, the `ALTER DEFAULT PRIVILEGES … FOR ROLE` trap. A bullet cannot
convey those; a snippet can.

**Nothing auto-loads rules today.** The `paths:` frontmatter documents which files a rule governs —
declarative metadata for humans and future tooling, not a live mechanism. A rule reaches an agent
explicitly when a skill references it via `${CLAUDE_PLUGIN_ROOT}/rules/<file>` (or when a shared
block mechanically injects a snippet). Code belongs in the rule because the rule is the **canonical
copy** — one place to bump, every pointer follows — not because anything loads it by glob. (If a
hook ever consumes `paths:`, rewrite this paragraph.)

**Code in a rule must have been run.** Not "looks right" — run. Every defect this repo shipped past
review was plausible-looking prose that nobody executed.

## Shared blocks: drift is a CI failure, not a discipline problem

When two or more skills genuinely need the exact same bytes inline (for example, the `Reviewed-tree:`
command across review and commit skills), duplicate them **mechanically**, never by hand:

````markdown
skills/my-review/SKILL.md          skills/smart-commit/SKILL.md
<!-- block: reviewed-tree -->      <!-- include: skills/my-review/SKILL.md#reviewed-tree -->
```bash                            ```bash
...                                ...same bytes, injected...
```                                ```
<!-- /block -->                    <!-- /include -->
````

Init skills point directly at `${CLAUDE_PLUGIN_ROOT}/rules/<file>` instead of copying rule blocks.

Use a block **only when two or more files genuinely need the same bytes**. A skill that can simply
*point* at its rule (`${CLAUDE_PLUGIN_ROOT}/rules/<file>`) should point — the init skills require the
full plugin install anyway (rules/ present), so "must stand alone" is not a reason to copy.

- `python3 scripts/sync_blocks.py` — **fails if any copy has drifted**, and **fails if a canonical
  block is not a well-formed unit** (unbalanced ``` fences, or fenced `toml`/`python` that does not
  parse — a block boundary must never cut through a fence or a TOML value). Runs inside
  `validate-skills.sh`, so CI runs it on every push.
- `python3 scripts/sync_blocks.py --fix` — regenerates the copies from their canonical blocks.

**The canonical block wins.** Change it there; run `--fix`; commit both. Skills may declare blocks too
(e.g. `skills/my-review/SKILL.md#reviewed-tree`, mechanically included by `iterative-review`,
`swarm-review`, `council-review`, and `smart-commit`; `skills/my-review/template.md#finding-format`,
included by `swarm-review/template.md`) — same mechanism, same gate.

This exists because "remember to keep them in sync" failed, repeatedly: `fastapi>=0.115` vs `>=0.118`,
four different `useradd` invocations, two divergent Dockerfiles. Enforce constraints with CI, not with
instructions — the same rule `rules/agents-md.md` gives you.

## Version pins

Pins are floors: every file that carries one tells the agent to check the current release and take it,
never to downgrade a project to match. Keeping them fresh here is still worth it — a stale floor is a
stale default for anyone who skips the check.

Bumping one is all-or-nothing: `scripts/validate-skills.sh` fails when the same pin diverges across
files (uv, python/node/golang/rust/postgres base images, distroless). Change every occurrence in one
commit.

## Per-skill `version:` — gated, not remembered

A skill with any file changed under `skills/<name>/` since the merge-base (`SKILL.md` or any
companion file/script) must declare a **higher** `version:` in `skills/<name>/SKILL.md`;
`scripts/validate-skills.sh` fails otherwise (check 4c). It compares against the base, not `HEAD` —
the convention is one bump per PR, so later commits on the same branch need no second bump. A skill
that only receives a propagated shared block or a companion edit still counts: its bytes changed,
consumers pin nothing, and the frontmatter version is the only signal that an installed skill moved.

The gate needs a base, and takes the cheapest one on offer: `CI_MERGE_REQUEST_DIFF_BASE_SHA` on
GitLab, the `pull_request` payload on GitHub, then a merge-base against `origin/<default-branch>`.
The first two cost one object — `git fetch --depth=1 origin <sha>` — so a merge-request pipeline
never needs the history, and `GIT_DEPTH: 0` / `fetch-depth: 0` is only the fallback for branch
pipelines. No base at all fails rather than skipping green. A tree that is not a git repository (a
tarball export, the unit tests' scratch trees) says so and skips; a checkout with **no `git`
installed** fails, because reporting that as "no repository" is how the gate silently stopped
gating in a CI image once.

## Bump the bundled `db_migrate.py`

`skills/fullstack-init/db_migrate.py` is [babs/db_migrate](https://github.com/babs/db_migrate) at a
release tag, byte-for-byte — never edited here. Projects copy it (`rules/postgres.md`), so a bump is
a PR in this repo, reviewed like code that runs DDL as the DBA:

```bash
TAG=v1.2.0
# Tags move, commits do not: resolve the tag to its commit (peeled `^{}` for an annotated tag) and
# fetch by SHA. The SHA goes in the PR description.
SHA=$(git ls-remote --tags https://github.com/babs/db_migrate.git "${TAG}" "${TAG}^{}" | tail -1 | cut -f1)
curl -fsSL "https://raw.githubusercontent.com/babs/db_migrate/${SHA}/db_migrate.py" \
  -o skills/fullstack-init/db_migrate.py
git diff skills/fullstack-init/db_migrate.py          # read it — this is the review
# then set the same version in rules/postgres.md ("babs/db_migrate vX.Y.Z")
```

`scripts/validate-skills.sh` (check 4b) fails when the version the rule states differs from the
file's `__version__`, when the rule states two versions, or when either side is missing.

## Add or change a rule

1. Create `rules/<topic>.md` with `paths:` frontmatter — the globs it applies to:

   ```yaml
   ---
   paths: **/*.py,**/pyproject.toml
   ---
   ```

2. Reference it from the skills that need it, **one explicit path per reference**:
   `${CLAUDE_PLUGIN_ROOT}/rules/<topic>.md`. Never brace-expand (`rules/{a,b}.md`) —
   `scripts/validate-skills.sh` cannot see those, so a typo'd rule would pass CI silently.
   A rule may also point at a sibling rule with a bare `rules/<topic>.md` path (e.g.
   `python.md` → `rules/design.md`); both forms are gate-checked for existence.

   **To point at a *section*, one form only** — the path, then the heading in parentheses and
   double quotes. Works for a rule or for another skill:

   ```markdown
   Copy the template from `${CLAUDE_PLUGIN_ROOT}/rules/dockerfile.md` ("Go build") verbatim.
   The canonical evidence bar lives in `skills/my-review/SKILL.md` ("The evidence bar").
   ```

   Matched as a substring of the target's markdown headings — so the heading may carry a trailing
   `(canonical for …)` — and it must match **exactly one**. Neither side counts `#` lines inside
   YAML frontmatter or inside ``` / ~~~ fences, so a pointer shown *as an example* in a fence is
   documentation, not a live pointer. The gate keys on the *path*: a `("…")` parenthetical is only a
   pointer when preceded by `rules/<file>.md`, `skills/<name>/<file>.md`, or a relative companion
   link `[<label>](<file>.md)` (resolved against the source file's directory), so ordinary prose
   like ``` `zap`'s "sugared" logger ``` is not checked. Line wraps between the path and the
   parenthetical are tolerated, and curly quotes are normalised.

   Sources scanned: `skills/**.md`, `rules/**.md`, and this file. Bare references (no section) are
   existence-checked too, for `rules/<file>.md`, `skills/<name>/<file>.md`, and relative links
   `[<label>](<file>.md)`.
3. If a skill must *show* the rule's code, wrap it in a `<!-- block: -->` and include it (above).
4. `bash scripts/validate-skills.sh` must pass.

**One pairing is gated by identifier set rather than by block or pointer**: the Go build-time var
block in `rules/golang.md` and the copy inside `go-init`'s `main.go` template must declare the *same
identifiers* (check 2c). They cannot be a shared block — the skill's copy lives inside a ```go fence,
where `<!-- include: -->` markers would end up in the generated `.go` file — so the gate compares
names, not bytes: indentation and default values may differ, the set may not. Restructuring either
`var ( … )` block away fails the gate rather than silently disabling it.

## Release

The plugin version is owned by the release **tag**, not by PRs. To cut a release:

1. Merge the feature PR(s) to `master`.
2. Push a semver tag: `git tag v1.2.0 && git push origin v1.2.0`.

The `release` workflow then writes `1.2.0` into `.claude-plugin/plugin.json` on `master`
(`chore(release): v1.2.0`) and publishes a GitHub release. Consumers with `autoUpdate: true`
pick up the new `master` at next Claude Code startup.

## Setup (once per clone)

```bash
pre-commit install   # the local hooks gate every commit; CI runs them too, but later is worse
```

## Test before opening a PR

```bash
# Load the plugin from your working tree in a throwaway session
claude --plugin-dir .

# Validate the marketplace + plugin manifests (offline, no API key)
claude plugin validate .

# What CI runs — the local hook invokes scripts/validate-skills.sh: frontmatter; rule and skill
# references AND the sections they point at; the Go build-var set agreeing between rules/golang.md
# and go-init; block drift incl. both gates' own unit tests; pin uniformity; the per-skill version
# bump; retired md2clip command forms plus md2clip --selftest; babysit watch-run.sh --selftest; recall's search tests; the review templates' finding typography
pre-commit run --all-files
```

## PR flow

Branch, commit ([Conventional Commits](https://www.conventionalcommits.org/)), push,
open a PR. CI runs `claude plugin validate .` on every push and PR. Once merged to
`master`, consumers with `autoUpdate: true` pick it up at next Claude Code startup.
