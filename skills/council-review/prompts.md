# Council Review Prompts & Report Template

## Round N brief (children get no history)

```
Council review, seat <Claude|Codex|Gemini>, round <N>. Review only: do not edit this tree, commit, push,
comment on PRs, or start subagents.
Tree: <abs path>. Base: <sha>. Scope: <feature review | review-fix only: verify accepted review items and regressions from Base; earlier branch commits stay out of scope>.
Intent: <intent>. Out of scope: <scope>. Baseline: <files, +lines tracked + untracked>.
Profile: <what it is, who uses it, real threat model>. Stop condition: <bar from step 1.4>.
Gate results: <commands + pass/fail, pre-existing failures named>.
Diff: git -C <tree> diff <base>; git -C <tree> status --short (read untracked files too).
Method: read <method>/SKILL.md and follow its Task, doctrine and Output
sections, report format from <method>/template.md. Skip its fix-scope menu and
self-grade. Break things only in a throwaway worktree named review-wt-<sha>-<seat>-<run>-<pid>.
Exclusive resources (database, fixed port, fixture server): <Claude seat: you hold the token |
Codex and Gemini seats: do not run, label the finding [unverified]>.
Hold to the smallest change; flag code, tests, mechanisms, or guards that frozen Intent does not need.
A defect that reproduces identically on Base, is not worsened by this diff, and sits outside Intent is out of scope (log, never a blocking Critical/High).
Close with:
SCORE: <0-10>/10
VERDICT: APPROVE | CHANGES
Reviewed-tree: <line stamped per my-review "Output">
```

From round 2, append: ledger (`fixed:` / `disputed:` / `accepted:` / `logged:` with evidence), diff since last round, and: *"review only the fixes' hunks, their callers, and their callees (or affected sections in docs/specs); verify the fixes hold and hunt for what they introduced; mark each old id `resolved` or `still open: <reason>`; re-raise waivers only on new evidence."*

## Cold seat brief

The round N brief for the full resolved diff from `<base>` (never widening past `<base>` onto earlier branch commits on a review-fix), keeping the frozen round-1 `Scope`, `Intent`, `Out of scope`, and `Baseline`, with `, round <N>` removed and nothing from the round 2 append: no ledger, delta diff, earlier finding, or mention of a previous round. Append: *"run the Call trace section of <method>/SKILL.md, and flag any mechanism or file in the diff that goes beyond frozen Intent."*

## Round N.5 rebuttal brief

```
Council rebuttal, seat <X>, round <N>.5. Your round <N> rules still hold; the tree has not changed.
The other seats' reports follow, verbatim. Answer with a delta, not a new report:
| Finding (seat:id) | agree / dispute / hold / withdraw | Evidence |
One row per finding of theirs (agree, or dispute with evidence: file:line, command output), per
finding of yours they contradict (hold with evidence that answers the objection, existing or new,
or withdraw), and per non-logged finding of yours they did not raise (hold with evidence that shows
this diff causes or worsens it or Intent covers it, existing or new, or withdraw). Then new findings
in your report format, changed severities as `<id>: <old> -> <new>`, and SCORE / VERDICT / Reviewed-tree.
--- Seat <Y> (<model>) ---
<report>
--- Seat <Z> (<model>) ---
<report>
```

## Final report template

```markdown
## Council review

Rounds: <N>. Outcome: agreed | agreed, waivers recorded | stuck | blocked

| Member | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus <ver> (<effort>) | 7/10 | 9/10 |
| GPT Sol <ver> (<effort>) | 8/10 | 10/10 |
| Gemini Neon <ver> (<effort>) | 8/10 | 9/10 |
```

- Round N.5 adds a `Round <N>.5` column. Suffix a cold seat's score with `(cold)`.
- Missing score: `no score` (never invent). Gemini unseated: 1-line reason, no row. State effort only when verified.
- Append: fixed / logged / accepted / escalated findings with reasons (any pre-existing `security` finding goes to the user only, never into this section), diff size before/after, gate result.
- If a PR/MR is open and user asked to update it: put this section in its description (edit description, never post a comment).
