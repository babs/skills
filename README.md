# skills

A set of Claude Code skills, packaged so they install **two ways** from the same
repo:

- as a **Claude Code plugin/marketplace** (`claude plugin ...`), and
- as **[skills.sh](https://skills.sh)** skills (`npx skills add ...`) — usable from
  Claude Code, Cursor, Codex, and any agent that reads the `SKILL.md` standard.

The repo root *is* the plugin: `.claude-plugin/` holds the manifests and
`skills/<name>/SKILL.md` is both the Claude plugin skills directory and skills.sh's
flat discovery layout.

## Install

### Claude Code (plugin)

```bash
claude plugin marketplace add babs/skills
claude plugin install babs@babs-skills
```

`babs/skills` is GitHub shorthand; the full URL
`https://github.com/babs/skills.git` works too.

#### Auto-update (recommended)

Third-party marketplaces have background auto-update **disabled by default**. Enable
it via the UI (`/plugin` → **Marketplaces** → `babs-skills` → **Enable auto-update**)
or:

```bash
CFG="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
jq '.extraKnownMarketplaces["babs-skills"].autoUpdate = true' "$CFG" > "$CFG.tmp" && mv "$CFG.tmp" "$CFG"
```

Manual fallback anytime: `claude plugin update babs@babs-skills`. The `plugin@marketplace` form is
required — a bare plugin name reports `Plugin "babs" not found`.

### skills.sh (any agent)

```bash
npx skills add babs/skills
```

This installs the `SKILL.md` files into the right per-agent skills directory
(`~/.claude/skills`, `~/.cursor/skills`, …) with cross-agent path detection.

## Status line (optional)

A width-adaptive Claude Code status line ships at
`statusline/statusline-command.sh`:

```
~/path (git::branch) | model | ctx: 26k/200k (13%) | q5h: 24% ⟳17:32
```

`q5h:` is the 5-hour quota window (used % + local reset time) from `rate_limits`
— shown only for Pro/Max subscribers and only after the first API response;
it colours yellow ≥75%, red ≥90%, and disappears entirely otherwise. The line
also shows a profile badge when `CLAUDE_CONFIG_DIR` points at a custom
`~/.claude-<profile>`.

Plugins can't set `statusLine`, and `statusLine.command` does **not** expand
`${CLAUDE_PLUGIN_ROOT}` — nor is the plugin cache path stable across updates. So
copy the script to a fixed location and point your settings at that path:

```bash
install -m 755 statusline/statusline-command.sh ~/.claude/statusline-command.sh

CFG="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json"
jq '.statusLine = {type: "command", command: "bash ~/.claude/statusline-command.sh"}' \
  "$CFG" > "$CFG.tmp" && mv "$CFG.tmp" "$CFG"
```

The script only ships with the full plugin install or a repo clone (a
single-skill skills.sh install won't carry it). The reset clock uses GNU `date`;
on macOS/BSD it's silently omitted while the percentage still shows.

## Skills

Invoked bare (`/smart-commit`) or namespaced (`/babs:smart-commit`) when a name
collides with another plugin.

> **Auto-triggering:** these skills carry trigger phrases in their descriptions, so
> the agent invokes them on matching intent without an explicit slash command — e.g.
> asking to commit routes through `smart-commit`, writing a Dockerfile routes through
> `dockerfile-init`. Installing the plugin therefore steers commits, reviews, and
> project scaffolding through these flows in every session. This is safe for
> mutating flows because `smart-commit` gates every git mutation interactively before
> running it, except rebasing the user's own open PR/MR onto its base and pushing with
> `--force-with-lease` when the tree is clean and the remote branch matches `HEAD`, and
> removing clean, unlocked linked worktrees (plus their local non-default branches)
> once verified merged.
> Three skills act unprompted once ordered: `implement-loop` commits on its
> feature branch and removes its merged worktree, `land-and-release` delivers up to the scope named (a bare "land"
> reaching dev, lab or local, and production only if named or if the project's notes say so),
> and `catch-up` settles already-obsolete threads, cleans up merged linked worktrees, or
> rebases and pushes with `--force-with-lease`
> when clean and checks pass (gating open PR/MR/issue closes and comments).
> To opt out, disable the plugin, or block a single skill with a
> permissions deny rule, e.g. `"deny": ["Skill(skill:*smart-commit)"]`.

### Project init

| Skill | Invocation | Description |
|-------|-----------|-------------|
| `dockerfile-init` | `/dockerfile-init` | Generate a production Dockerfile or align an existing one to the standard; auto-triggers on Dockerfile creation intent |
| `fullstack-init` | `/fullstack-init` | Initialize a FastAPI + PostgreSQL + React project (single image — the SPA is built and served by the backend), or align an existing one; auto-triggers on new-full-stack-app intent |
| `go-init` | `/go-init` | Initialize a new Go HTTP service or align an existing one to the standard; auto-triggers on new-Go-service intent |
| `python-init` | `/python-init` | Initialize a plain Python FastAPI service — no database, no UI (those go to `fullstack-init`) — or align an existing one; auto-triggers on new-Python-project intent |

### Spec → implement

After `spec-feature`, the agent offers both loops and the user picks: `ship-feature` when they stay,
`implement-loop` when they leave. Neither is the default; an unstated mode is a question, not a guess.

| Skill | Invocation | Description |
|-------|-----------|-------------|
| `spec-feature` | `/spec-feature` | Turn a feature request into `specs/NNN-slug.md` — problem, scope, out-of-scope, acceptance criteria, phases with a measurable DoD — before any code; auto-triggers when a feature is proposed |
| `ship-feature` | `/ship-feature` | Human-paced quality loop against an approved spec: implement → tests → my-review in a fresh reviewer agent → fix per category triage (Critical/High and `doc-fact` always, Medium/Low when `bug`, `security` or `doc-form`, the rest logged) → re-review after a Critical/High fix in code → swarm-review when risky → tests + coverage → smart-commit → self-grade |
| `implement-loop` | `/implement-loop` | Autonomous multi-phase build loop from a handoff/plan/ticket/spec: each slice built by a worker agent or inline (asked up front) → test + dual guards → review in a fresh reviewer agent → address (edge cases) → coherence → commit → repeat, with per-phase DoD, front-loaded questions, optional isolated git worktree, escalation on design forks, a pre-PR `council-review` when available, a human merge gate, and a closing self-grade |

`ship-feature`, `implement-loop` and `iterative-review` dispatch subagents through the `Agent` tool;
without it they run inline and say so.

### Review → commit → land

| Skill | Invocation | Description |
|-------|-----------|-------------|
| `my-review` | `/my-review` | Thorough review of all project changes; auto-triggers before committing feature work; self-grades the fixes it applied |
| `iterative-review` | `/iterative-review` | Iterate review + fix rounds on changed code until the tree is clean, each round in a fresh reviewer agent, plus a full-scope reviewer with no history in round 2 when an invariant changes and always in round 3; self-grades the fixes it applied |
| `swarm-review` | `/swarm-review` | Multi-perspective parallel review: one focused agent per selected angle (functional, resiliency, tests, quality + coherence always; security and docs when the change calls for them), two rounds at most, with a full-scope pass with no history when an invariant changes or after round 2, then consolidated findings |
| `council-review` | `/council-review` | Cross-provider review loop: Claude Opus, GPT Sol and, when available, Gemini Neon review in parallel, score out of 10, a rebuttal round (N.5) on a contested Critical/High finding, fix and re-review until all approve, one seat with no history in round 2 when an invariant changes and always from round 3 (T3 `delegate_task`, `codex exec` and `agy` under `bwrap` elsewhere); adapted from [t3dotgg/tstack](https://github.com/t3dotgg/tstack) `council` + `sol-loop` (MIT, notice in `skills/council-review/LICENSE-tstack`) |
| `tavic-sweep` | `/tavic-sweep` | Defensive, static, read-only codebase audit (security, data corruption, resilience) using TAVIC (*Threat-led Adversarial Verification In Code*): threat model, tiered parallel isolated scanners, independent adversarial verification (2nd verifier on any refuted Critical/High), SQLite WAL ledger, live dashboard, and `.xlsx`/Markdown reports; methodology references [anthropics/defending-code-reference-harness](https://github.com/anthropics/defending-code-reference-harness) (Apache-2.0, notice in `skills/tavic-sweep/LICENSE`) |
| `smart-commit` | `/smart-commit` | Interactive branch, conventional commit, push, and MR/PR creation with user validation; auto-triggers on any commit intent in interactive sessions |
| `land-and-release` | `/land-and-release` | Delegated delivery from branch to the scope named: review, PR, CI, merge, issues, release; "land" also delivers through dev, lab or local and reads the version live. Production only when named or when the project's notes say so |
| `babysit` | `/babysit` | Watch CI, a deploy or a long job with a cheap watcher agent (in T3, the PR watch) that reports the raw outcome; verify and handle PR/MR review comments with technical pushback when warranted (review-feedback section adapted from [obra/superpowers](https://github.com/obra/superpowers), MIT, notice in `skills/babysit/LICENSE-superpowers`); the main thread decides |

### Tools / helpers

| Skill | Invocation | Description |
|-------|-----------|-------------|
| `privatebin` | `/privatebin` | Upload text or a file to PrivateBin, returning both the share URL and the delete URL |
| `md-to-html-clipboard` | `/md-to-html-clipboard` | Render Markdown to HTML into the system clipboard for paste into Teams/Outlook/Confluence |
| `sitrep` | `/sitrep` | Live status of the current work, read now: done, in progress, blocked, what needs the user; in T3 Code, one line per thread of the project |
| `shall-settle` | `/shall-settle` | Settle a T3 Code thread only once nothing waits on the user, an agent, a watcher, a schedule or unpushed work; clears the `⁉️` title marker, sets it when something is still open |
| `catch-up` | `/catch-up` | Re-enter an old thread or branch: clean up and settle obsolete work (gating open PR/MR/issue closes and comments) or rebase cleanly onto latest base and summarize in 15 seconds; manages the `⁉️` marker in T3 Code; adapted from [t3dotgg/tstack](https://github.com/t3dotgg/tstack) `catch-up` (MIT, notice in `skills/catch-up/LICENSE-tstack`) |
| `recall` | `/recall` | Find past conversations, decisions and commands by topic across T3 threads, Claude Code transcripts, project memories and shell history |
| `handoff` | `/handoff` | Write a handoff document into the project scratchpad and start the next agent with the tools at hand, or print a paste-ready prompt; adapted from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, notice in `skills/handoff/LICENSE`) |

## Caveat — init skills need `rules/`

`dockerfile-init`, `fullstack-init`, `go-init`, and `python-init` read shared standards from
`rules/*.md` via `${CLAUDE_PLUGIN_ROOT}`. That variable is only set on a **full
plugin install** (the Claude Code path above), where the whole repo — including
`rules/` — is present. A standalone single-skill install via skills.sh installs only
that skill's directory and **won't** carry the sibling `rules/`, so those four
skills are best used through the Claude plugin install.

For all four init skills (`dockerfile-init`, `fullstack-init`, `go-init`, and `python-init`) this is
a hard dependency: canonical Dockerfiles, `.dockerignore` lists, Python dependency floors and
`[tool.mypy]` config, `run.sh`, and PostgreSQL/React reference implementations live **only** in
`rules/*.md` (single source of truth), so a standalone single-skill install cannot scaffold them.

`implement-loop`, `ship-feature`, `my-review`, and `swarm-review` optionally read
`${CLAUDE_PLUGIN_ROOT}/rules/testing.md` (adapted from [obra/superpowers](https://github.com/obra/superpowers), MIT, notice in `rules/LICENSE-superpowers`) when installed as a full plugin; they still work standalone
when `rules/` is absent.

`land-and-release` calls `/my-review`, `/smart-commit` and `/babysit`. On a standalone install it falls back to
an equivalent review skill, a direct commit and `gh pr checks --watch`.

`rules/` also holds standalone reference standards (currently `github-actions.md`)
not wired to any skill — kept as published coding standards.

## Caveat — `fullstack-init` ships a vendored external tool

Projects scaffolded by `fullstack-init` run their database migrations with
[babs/db_migrate](https://github.com/babs/db_migrate) — a single file **bundled in this plugin**
(`skills/fullstack-init/db_migrate.py`, at the version `rules/postgres.md` states; the validator keeps
the two in agreement) and **copied** into the project, never fetched at scaffold time. The project
commits its copy, so the shipped version is whatever its repo holds. It is not a PyPI dependency. It
executes DDL with the migration credential, so diff it on every upgrade like any other code. Bumping
the bundled copy is a PR here (CONTRIBUTING, "Bump the bundled db_migrate.py").
Its [`llms.txt`](https://github.com/babs/db_migrate/blob/master/llms.txt) is the agent-facing usage
reference (linked at `master` for readability — the bundled copy itself is version-pinned).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
