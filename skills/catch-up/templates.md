# Catch up output templates

Omit `settled` and `marker` fragments outside T3. Omit `Left untouched` if none.

`<m>`: `cleared` after removing a marker (`cleared, title regenerating` after `regenerate_title`), `unchanged` otherwise.

## Drop, settled

If T3 items block settling, replace `settled · marker <m>` with `not settled · marker set` and add `- **Blocks settling**: <items>`.

```markdown
DROP: <thread or branch> · settled · marker <m>

- **Reason**: <one-line proof: merged PR/MR link, base commit or teammate PR/MR>
- **Cleaned**: <stopped handles/units, unwatched PRs/MRs, merged worktrees/branches, or none>
- **Left untouched**: <dirty files or unhandled items>
```

## Drop, gated

Waiting on user go-ahead for external forge mutations:

```markdown
DROP: <thread or branch> · pending go · marker set

- **Reason**: <one-line proof>
- **Proposed**:
  - `<exact gh/glab command>` (<one-line reason or handoff text>)

Awaiting your go-ahead to run these and settle.
```

## Continue

```markdown
CONTINUE: <thread or branch> · marker <set|<m>>

- **What**: <one sentence on the problem and why it still matters>
- **Where**: <PR/MR and issue links, what is built, rebase/rework status, live CI/review state>
- **Left**:
  - <1-3 concrete blockers or remaining items>
- **Next**: <one concrete action or single decision, recommendation first, confidence high/medium/low + one-line reason>
```

## Busy

Target is another T3 thread with `activeRunId` set or non-empty `pendingBackgroundTasks`, a delegated child (`parentThreadId` set), or not found in `t3_thread_list`:

```markdown
BUSY: <thread> · not touched (<active run|background tasks|not found or child thread>)
```
