---
name: council-review
description: Use when the user says "council", "council review", "quorum review", "cross-provider review", "review with Sol", "review with Codex", "review with Gemini", or `/council-review`, or wants a change reviewed by another model family before commit.
# ToolSearch: T3 tools and SendMessage are deferred and must be loaded before the first call.
allowed-tools: Bash, Read, Write, Edit, Grep, Glob, Agent, AskUserQuestion, ToolSearch, mcp__t3-code__orchestrator_capabilities, mcp__t3-code__delegate_task, mcp__t3-code__task_cancel, mcp__t3-code__task_status, mcp__t3-code__t3_thread_send, SendMessage, TaskStop
version: "1.3.0"
---

# Council review

Each round, Claude Opus, GPT Sol and, when available, Gemini Neon review the same tree in parallel.
On a contested Critical/High finding, each seat reads the others' reports and answers them
in its own session (round N.5). You consolidate, fix, gate, and dispatch a fresh round until every
seated member approves.

## Members

| Seat | Default | Effort |
|---|---|---|
| Claude | latest Claude Opus | `high` |
| Codex | `gpt-6.1-sol` (`<sol-id>` below) | `high` (never `ultra`: it delegates) |
| Gemini (optional) | latest Gemini Neon | `high` (`thought_level` in T3, id suffix in the CLI) |

- Members the user names win over the defaults. `gpt-6.2-sol` never sits: named, say so and use the
  default.
- Resolve ids every run: `orchestrator_capabilities` in T3 (again with `search: "sol"` for Codex: the
  short list truncates), `codex debug models | jq -r '.models[].slug'` elsewhere. Never pass an
  unlisted id. `<sol-id>` = the Codex model the user named (bar `gpt-6.2-sol`), else `gpt-6.1-sol` if
  listed, else the highest-versioned (`sort -V`) listed Sol other than `gpt-6.2-sol`; none left: the
  seat is unreachable. Pass it explicitly (`target.model` in T3, `-m` in the CLI): T3 reports
  `executedModel: null`, so the requested id is the only record.
  Gemini CLI, inside the jail (`A` and `J` from "Dispatch a round"):
  `bwrap "${J[@]}" --overlay-src "$A" --tmp-overlay "$A" agy models | awk -F'\t' '$1 ~ /^gemini-[0-9.]+-neon-high$/ {print $1}' | sort -V | tail -1`.
- An unreachable Claude or Codex seat is a blocker. Report it and stop. Never substitute a model or
  run with one seat: a council of one is a `my-review`.
- The Gemini seat sits if T3 lists a Neon model under `antigravity`, or else if that jailed command
  prints a Neon id. Otherwise run without it and say so in the report. Never substitute another Gemini.

## 1. Before round 1

1. Resolve the scope and base per `skills/my-review/SKILL.md` ("Scope on a feature branch"). Empty
   diff: stop and say so.
2. Fix what is already known (open PR comments, failing checks) before the council sees the tree.
3. Run the project gate (build, lint, tests, `pre-commit run --all-files` if configured). Note
   pre-existing failures, replayed on the base. The results go in the brief so members do not rerun
   the full suite against shared resources.
4. Write intent, out-of-scope and the stop condition in 1-3 sentences: what "good enough" means
   for this change (e.g. "the 3 known leaks are blocked, no false positive"), not a spec AC. A
   Critical/High is fixed regardless; a Medium/Low outside the stop condition is logged.
   - Doc-only change (code vs doc per `skills/my-review/SKILL.md` ("Triage — what gets fixed")): one
     round plus its N.5; a Critical/High still disputed after it is **Stuck**, the user decides.
   - The council reviews code and plans, never item by item on data (triage rows, inventories): one
     judge plus an evidence pass handles data, the council sees only the disputed items.
5. Resolve `<method>` = absolute path of `../my-review/` from this skill's base directory, never the
   tree under review. `test -r <method>/SKILL.md && test -r <method>/template.md`, else stop and report.
6. Run `mktemp -d "$(git -C <tree> rev-parse --absolute-git-dir)/council-review.XXXXXX"` once;
   `<scratch>` = the absolute path it prints. One per run; files there never move the
   `Reviewed-tree:` digest. Remove it at the end of the run, `chmod -R u+rwx` first.

## 2. Dispatch a round

One message, one call per seat, in parallel.

**T3** (`orchestrator_capabilities` lists the Claude and Codex providers): one `delegate_task` per seat with
`role: "review"`, `mode: "async"`, `isolation: "shared"` (a `worktree` child sees `HEAD` without the
uncommitted work), `target.providerInstanceId`, `target.model`, effort in `target.options` under the
option id that model lists (`reasoningEffort` for Codex, `effort` for Claude), and a new
`clientRequestId` per seat per round. Keep each `taskId` and `childThreadId`. Never `t3_thread_send`
a review, except the round N.5 rebuttal ("3b. Rebuttal").
Gemini goes to the `antigravity` provider, effort under `thought_level`. If T3 does not list it or
refuses it (`provider_unavailable`, not authenticated), run that seat through the CLI below when the
CLI conditions in "Members" hold; otherwise it does not sit.

**Elsewhere**: Claude seat via `Agent` (`general-purpose`, `model: "opus"`, no `isolation`); keep its
agent id. Codex seat in the background, PID recorded, one brief file per seat:

```bash
codex exec -m <sol-id> -c model_reasoning_effort=high -s read-only -C "<tree>" --json \
  -o "<scratch>/sol-r<N>.md" - < "<scratch>/brief-codex-r<N>.md" > "<scratch>/sol-r<N>.jsonl"
```

Gemini seat, same way:

```bash
A=~/.gemini/antigravity-cli
J=(--ro-bind / / --dev /dev --proc /proc
   --setenv TMPDIR /dev/shm --unshare-pid --die-with-parent --chdir "<tree>")
U="<scratch>/agy-r<N>-upper" W="<scratch>/agy-r<N>-work"
O=(--overlay-src "$A" --overlay "$U" "$W" "$A")
chmod -R u+rwx "$U" "$W" 2>/dev/null || :; rm -rf "${U:?}" "${W:?}" && mkdir -p "$U" "$W" \
  && bwrap "${J[@]}" "${O[@]}" agy --model <neon-id> --dangerously-skip-permissions \
    --print-timeout 30m --output-format json \
    -p "Read <scratch>/brief-gemini-r<N>.md and follow it exactly." > "<scratch>/gemini-r<N>.json" \
  && jq -er '.response | strings | select(length > 0)' "<scratch>/gemini-r<N>.json" \
    > "<scratch>/gemini-r<N>.md"
```

- Never swap `bwrap` for `agy --sandbox` (shell writes pass) or `--mode plan` (aborts on the first
  shell command).
- `--overlay-src` must sit right before its `--overlay`/`--tmp-overlay`, else bwrap exits 1.
- `jq -e '// empty'` passes `""`; keep the `strings | select(length > 0)` form.
- The host filesystem is read-only. `agy` state goes to the round's `$U`/`$W` pair, never to `$A`:
  `--tmp-overlay` drops the conversation and round N.5 cannot resume it; one pair per round keeps
  round N+1 fresh. Remove the pair, `chmod -R u+rwx` first (a whiteout leaves a mode-000
  `work/work` that `rm -rf` cannot empty), once round N+1 is dispatched.
  `TMPDIR` (`/dev/shm`, the jail's own tmpfs) is thrown away at exit. Host sockets (session bus,
  docker, ssh agent) stay reachable: past file writes, the brief is the guard.
- Keep the redirect outside the jail. Pass the brief by path: one argument caps at 128 KiB.

The brief goes through a file: a quoted argument lets the shell expand `$` and backticks in it. A
read-only sandbox blocks throwaway worktrees, so tell Sol and Gemini to label findings they could not
execute `[unverified]`.

Wait for the completion notices. Do not poll, and do not edit the tree while a round runs.

### Brief (children get no history)

```
Council review, seat <Claude|Codex|Gemini>, round <N>. Review only: do not edit this tree, commit, push,
comment on PRs, or start subagents.
Tree: <abs path>. Base: <sha>. Intent: <intent>. Out of scope: <scope>.
Profile: <what it is, who uses it, real threat model>. Stop condition: <bar from step 1.4>.
Gate results: <commands + pass/fail, pre-existing failures named>.
Diff: git -C <tree> diff <base>; git -C <tree> status --short (read untracked files too).
Method: read <method>/SKILL.md and follow its Task, doctrine and Output
sections, report format from <method>/template.md. Skip its fix-scope menu and
self-grade. Break things only in a throwaway worktree named review-wt-<sha>-<seat>-<pid>.
Exclusive resources (database, fixed port, fixture server): <Claude seat: you hold the token |
Codex and Gemini seats: do not run, label the finding [unverified]>.
Hold to the smallest change; flag code, tests or guards the intent does not need.
Close with:
SCORE: <0-10>/10
VERDICT: APPROVE | CHANGES
Reviewed-tree: <line stamped per my-review "Output">
```

From round 2, append: the ledger (`fixed:` / `disputed:` / `accepted:` / `logged:` with evidence), the diff since
the last round, and "review only the fixes' hunks and their callers; verify the fixes hold and hunt for what they introduced; mark each old id
`resolved` or `still open: <reason>`; re-raise waivers only on new evidence".

## 3. Collect

A seat has delivered when you hold its report text. A status line or an idle event is not a report.
A T3 completion notice without the report text: fetch it once with `task_status`.
On a missing report, error or timeout: stop the seat by its launch handle (`task_cancel` a
`delegate_task`, `TaskStop` an `Agent`, kill a CLI PID; an empty output file is no report) and
re-dispatch it once.
Still nothing: the seat is `NOT DELIVERED`. Claude or Codex: the round cannot approve, and you stop
and report. Gemini: it leaves the council for the rest of the run, noted in the report.

Recompute `Reviewed-tree:` in the tree and require equality with each report. Mismatch: re-dispatch
once; still mismatched, the seat is `NOT DELIVERED` as above.

## 3b. Rebuttal (round N.5)

Run it when any of these holds, else go to 4:

- a seat contradicts another seat's Critical or High finding;
- the seats rate one finding 2+ severity levels apart across the High line (one says Critical or
  High, another Medium or below).

At most one per round, outside the budget. Do not edit the tree between round N and N.5: the
digest must not move.

Before sending, recompute `Reviewed-tree:`. If it differs from round N's, stop and report: the tree
moved.

Each seat answers in its own session, through the channel that launched it in round N, in parallel:

- `delegate_task`: `t3_thread_send` to its `childThreadId`, `mode: "queue"`, new `clientRequestId`.
  Never `freshContext`. Keep the returned `taskId` and wait for its completion notice.
- `Agent`: `SendMessage` to its agent id.
- `codex exec`: in the background, PID recorded. `resume` takes no `-C` or `-s`; the `cd` and
  `-c sandbox_mode` replace them. `exec` makes the recorded PID codex's, not a subshell's.

  ```bash
  SID=$(jq -er 'select(.type=="thread.started").thread_id | strings | select(length > 0)' \
      "<scratch>/sol-r<N>.jsonl") \
    && cd "<tree>" && exec codex exec resume -m <sol-id> -c sandbox_mode='"read-only"' \
      -c model_reasoning_effort=high -o "<scratch>/sol-r<N>.5.md" "$SID" - \
      < "<scratch>/rebuttal-codex-r<N>.md"
  ```

- `agy`: in the background, PID recorded, same `J`, `U`, `W` and `O`, no `rm` or `mkdir`. An empty
  id would start a new conversation, hence the guard.

  ```bash
  CID=$(jq -er '.conversation_id | strings | select(length > 0)' "<scratch>/gemini-r<N>.json") \
    && bwrap "${J[@]}" "${O[@]}" agy --model <neon-id> --dangerously-skip-permissions \
      --print-timeout 30m --output-format json --conversation "$CID" \
      -p "Read <scratch>/rebuttal-gemini-r<N>.md and follow it exactly." \
      > "<scratch>/gemini-r<N>.5.json" \
    && jq -er '.response | strings | select(length > 0)' "<scratch>/gemini-r<N>.5.json" \
      > "<scratch>/gemini-r<N>.5.md"
  ```

Rebuttal brief:

```
Council rebuttal, seat <X>, round <N>.5. Your round <N> rules still hold; the tree has not changed.
The other seats' reports follow, verbatim. Answer with a delta, not a new report:
| Finding (seat:id) | agree / dispute / hold / withdraw | Evidence |
One row per finding of theirs (agree, or dispute with evidence: file:line, command output) and per
finding of yours they contradict (hold with evidence that answers the objection, existing or new,
or withdraw). Then new findings in your report format, changed severities as `<id>: <old> -> <new>`,
and SCORE / VERDICT / Reviewed-tree.
--- Seat <Y> (<model>) ---
<report>
--- Seat <Z> (<model>) ---
<report>
```

A rebuttal that is missing, errors, times out or stamps another digest: stop it by its N.5 handle,
no retry. The seat keeps its round N report, noted in the report. Otherwise apply its delta to its
round N report (withdrawn findings dropped, severities changed, new findings added, its `agree` rows
added to those findings' `Seats`) and use the result in 4. Once all are collected, recompute
`Reviewed-tree:`; if it moved, stop and report. A round N.5 answer counts as one reply in 6.

## 4. Consolidate and triage

Print every report in full, round N.5 deltas included (the user does not see child output), then one
merged table:

| ID | Sev | Seats | Finding | Bucket | Fix / reason |
|---|---|---|---|---|---|
| H1 | High | all | `file:line` claim | Fix | `class`: test that fails without it |

- Dedupe on `file:line` + root cause. `Seats` = `all`, or the seats that raised it
  (`Claude+Gemini`).
- Check every finding yourself. A finding raised by every seat is not proof; a single-seat finding is
  not noise.
- Buckets per `skills/iterative-review/SKILL.md` ("Loop") step 2: **Fix**, **Log** (also any
  Medium/Low outside the step-1.4 stop condition), **Accept**, **Escalate**.
- When seats contradict each other, put each claim and your evidence in the row. Do not average.

Proceed to fixes without waiting for approval, as in `iterative-review`.

## 5. Fix and gate

- Smallest fix per Fix row, tier per `skills/my-review/SKILL.md` ("The fix bar"). Prefer delete or
  narrow over a new helper, lock, cache or option.
- Disagree with evidence (`file:line`, test, output). Do not agree to end the loop.
- Re-run the gate. Compare `git diff --shortstat <base>` with the pre-review figure: if the review grew
  the diff, cut first.
- A fix that reverses an earlier round's fix is a design disagreement: stop and surface it.

## 6. Next round or stop

Budget: 3 rounds; a doc-only change gets one round plus its N.5 (step 1.4). Up to 5 only for
security, auth, permissions, data loss or concurrency while a Critical/High with evidence stays
open, or when the user asks. Severity follows the tool's real threat model: on a local, single-user
or read-only tool, an attacker who must already write the user's files or home is `exotic`, logged.

| State | Action |
|---|---|
| Every seated member `APPROVE` on the current digest, no Escalate open, gate green | **Agreed.** Stop. |
| No Critical/High fix in code since the last round, no Critical/High open, every open finding Logged or Accepted, gate green | **Agreed, waivers recorded.** Stop. Other fixes made since are re-read inline (diff, targeted tests cited) and listed in the report. |
| An Escalate finding open, an item disputed after two replies, or budget spent | **Stuck.** Show each side in 2-3 lines; the user decides. Budget end is not approval. |
| A Critical or High fix in code since the last round, or a Critical/High disputed | Next round, fresh dispatch for every seat. |
| Any other state | **Stuck**, handled as above. |

First matching row wins.

Do not commit or push between rounds.

## 7. Report

At exit, print:

```markdown
## Council review

Rounds: <N>. Outcome: agreed | agreed, waivers recorded | stuck | blocked

| Member | Round 1 | Round 2 |
| --- | --- | --- |
| Claude Opus <ver> (<effort>) | 7/10 | 9/10 |
| GPT Sol <ver> (<effort>) | 8/10 | 10/10 |
| Gemini Neon <ver> (<effort>) | 8/10 | 9/10 |
```

- A round N.5 adds a `Round <N>.5` column.
- A seat that gave no score: `no score`. Never invent one. Gemini never seated: one line saying why
  (no Neon id, no `bwrap`), no table row. Effort only when it was set and verified.
- Then: fixed / logged / accepted / escalated findings with reasons, diff size before and after, gate result.
- If a PR/MR is open and the user asked to update it, put this section in its description. Edit the
  description, never post a comment.

Stamp an `agreed` exit (waivers or not) when its digest equals the last round's, or when every
change since was re-read inline per step 6 (diff, covering tests, result printed): stamp the current
digest then. Any other exit prints no `Reviewed-tree:` line: what changed after the last round is
unreviewed.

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

The self-grade closes the loop at exit, not per round. "What the machinery caught" names the seat.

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
