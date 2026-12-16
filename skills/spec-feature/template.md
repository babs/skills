# NNN - <Feature name>

**Status**: draft | approved | in progress | shipped
<!-- draft -> approved (user) -> in progress (ship-feature or implement-loop on phase 1) -> shipped (all phases done) -->
**Requested by**: <who>
**Date**: <YYYY-MM-DD>

## Problem

What hurts today, for whom, in one paragraph. No solution here.

## Solution

What the app does after this ships, in plain language. No SQL, no class names.

## Scope

- Bullet list of what is included.

## Out of scope

- Bullet list of what is deliberately not built now.

## Acceptance criteria

Checkable statements; each becomes a test. Number `AC1`, `AC2`, ... and never renumber. Dropped ACs stay struck through (`- [ ] ~~**AC4** ...~~`). Cite `AC3` here, `NNN-AC3` outside (`<prefix>-NNN-AC3` if header has `**AC prefix**: <prefix>`).

- [ ] **AC1** Given <state>, when <action>, then <observable outcome>.
- [ ] **AC2** An unauthenticated user gets 401 on <route>.
- [ ] **AC3** An empty result set renders "<empty message>", not a spinner or error.

## Phases

Each phase ships independently and ends green with a checkable DoD. Every phase declares **Covers** (`none` if none) and **Data model impact** (`ship-feature` keys on it). Every active AC appears under at least one phase's **Covers**.

### Phase 1 - <name>
- Work: <what gets built>
- **Covers**: <AC1, AC2>
- **Data model impact**: <none | tables/columns this phase changes>
- **DoD**: <command or observable check>

### Phase 2 - <name>
- Work: ...
- **Covers**: <AC3>
- **Data model impact**: <none | ...>
- **DoD**: <command or observable check>

## Data model impact (summary)

All tables, columns, and indexes touched (`None` is valid).

## Open questions

- [ ] Must be empty before implementation starts.

## Decisions

Routine calls made while writing this spec (visible and overturnable):
- <decision>: <reason>.

## Logged deviations

Review findings logged per `my-review` Triage, read at merge time:
- <finding, category>: <reason>.
