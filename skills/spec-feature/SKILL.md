---
name: spec-feature
description: Turn a feature request into a written spec at specs/NNN-slug.md before coding ("add a feature", "spec this out", "write a spec", "I want the app to do X"). Always spec and validate before invoking ship-feature or implement-loop.
allowed-tools: Read, Write, Edit, Glob, Grep, AskUserQuestion
version: "1.3.1"
---

# Spec a feature

Write a checkable contract in `specs/` before any code is written.

## 1. Interrogate (one batch)

Read the request and existing context (`specs/README.md`, `docs/`, `AGENTS.md`, models, routes). Resolve gaps:
- Who uses it and why; what changes for them.
- Data touched (new tables/columns, backfills) and what is explicitly out of scope.
- Error/edge behaviour (empty input, missing permission, dependency down).
- Access control & personal data: any feature storing names, emails, or personal identifiers **re-opens auth**; state it and stop for a human instead of inheriting "no auth".
- Checkable definition of done.

Ask open questions in **one batch** (`AskUserQuestion`). Decide routine reversible details yourself and record them under `## Decisions`.

## 2. Write `specs/NNN-slug.md`

`NNN` = next free 3-digit number (`001`+); create `specs/` and `specs/README.md` if absent. Use [template.md](template.md).

**Small features**: keep Problem, Solution, Acceptance criteria, and a single phase; drop unused sections. Every feature still gets a spec file.

## 3. Validate & choose loop

Show the spec (at minimum the acceptance criteria) and wait for approval before any code. Set `Status: approved` and add the row to `specs/README.md`.

Offer both implementation loops in one line each unless user instructions already pick one (never default silently):
- `ship-feature`: user stays in the loop, sees each review, approves each fix scope.
- `implement-loop`: runs every phase autonomously; user reviews at merge.

## Output

Report file path, acceptance criteria, and any blocking open questions (if any remain, state that implementation must not start).
