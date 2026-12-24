---
name: catch-up
description: Use when returning to an old thread or branch ("catch up", "catch me up", "pick this back up", "is this branch still needed?").
# ToolSearch: T3 tools are deferred and must be loaded before the first call.
allowed-tools: Bash, Read, Grep, Glob, ToolSearch, CronList, TaskStop, mcp__t3-code__t3_pending_request, mcp__t3-code__t3_project_read, mcp__t3-code__t3_thread_list, mcp__t3-code__t3_thread_read, mcp__t3-code__list_thread_pull_requests, mcp__t3-code__list_scheduled_tasks, mcp__t3-code__unwatch_pull_request, mcp__t3-code__t3_thread_organize, mcp__t3-code__t3_thread_update
version: "1.1.0"
---

# Catch up

Get back into flow on an old thread or branch with minimal cognitive load, or clear and settle it when the work is no longer needed.

## Scope

- Works in T3 Code and outside it. Load `mcp__t3-code__t3_thread_organize` and `mcp__t3-code__t3_thread_update` via one ToolSearch `select:` call; if absent, skip T3 steps.
- Target in T3: this thread by default (`currentThreadId` from `t3_thread_list`). Given a thread id or link, locate it via `t3_thread_list` (`includeSubagents: false`, `limit: 100`, paging with `cursor`: try `titleContains` from a link with `allProjects: true` first, else current project then `allProjects: true` without `titleContains`): if not found or `parentThreadId` is set, stop untouched (`Busy` template). Else read it with `t3_thread_read` (`view: "activity"`, small `limit`): if `target != currentThreadId` and (`activeRunId` is set or `pendingBackgroundTasks` is non-empty), stop immediately before touching title, git or settle state (`Busy` template). Otherwise pass its `threadId` to `t3_pending_request`, `list_thread_pull_requests`, `t3_thread_update`, `unwatch_pull_request` and `t3_thread_organize`, and run `git`, forge CLIs and focused checks in its `worktreePath` (else its project's `workspaceRoot` from `t3_project_read`).
- Another thread: running delegated tasks and background work come from `pendingBackgroundTasks`; session crons cannot be listed from here. Never call `task_status` or read a thread with `parentThreadId` (marks results delivered).
- Detect forge from `git remote get-url origin`: `gh` for GitHub, `glab` for GitLab.

## Authorization

- **Auto on invocation**: live read checks, T3 `⁉️` marker updates, `unwatch_pull_request`, `t3_thread_organize action:settle` once clear, local task-resource cleanup by handle/PID/unit, gateless merged worktree cleanup on **DROP** (never the thread's own T3 worktree), and on **CONTINUE** a clean in-place rebase plus `git push --force-with-lease` on our own PR/MR branch when checks pass.
- **Gated (propose exact command and text, then stop)**: closing an open PR/MR or issue, posting any comment on a PR/MR or issue.
- Never merge, retarget or close a teammate's PR/MR. Never add AI attribution, bot headers or `Co-Authored-By` unless the target repo explicitly requires disclosure.

## Marker (T3 only)

Attention marker: `⁉️` (U+2049, with or without U+FE0F). Only leading markers count; one elsewhere in the title is user content.

- **Clear** (first step before checks once the `Busy` check passes, and again right before `settle`): read `thread.title`; if it starts with the marker, strip leading markers and spaces and call `t3_thread_update action:rename` (if nothing remains, skip rename; on settle call `regenerate_title`).
- **Set**: re-read `thread.title`, strip leading markers and spaces, rename to `⁉️ <cleaned title>` (or `⁉️` if empty).

## 1. Check

Run live checks in parallel:

- **Git**: when a remote exists, `git fetch origin`. Record `<branch>` (`git branch --show-current`) and `<pre-sha>` (`git rev-parse HEAD`). Check `git status -sb`, `git worktree list`, and once `<base>` is resolved: `git log --oneline <base>..HEAD` and `git log --oneline HEAD..<base>` (plus `git log --oneline <base>..<thread.branch>` when `thread.branch` differs from `<branch>` and `refs/heads/<thread.branch>` exists). When `origin/<branch>` exists, record `<remote-sha>` (`git rev-parse origin/<branch>`) and check `git log --oneline HEAD..origin/<branch>` and `git log --oneline origin/<branch>..HEAD`.
- **Forge** (when a remote exists): inspect linked PR/MR(s) (`gh pr view <url|branch> --json state,author,baseRefName,headRefName,headRepository,url,statusCheckRollup` / `glab mr view <id|branch> -F json`, using URLs/IDs from `list_thread_pull_requests` or `thread.branch` when set) and issues, plus recent merged and open PRs/MRs on `<base>` touching the same area. Resolve `<base>` from the linked PR/MR target (`origin/<baseRefName>` / `origin/<target_branch>` if present on `origin`), or the default branch (`origin/HEAD` / local default) otherwise.
- **Session & T3 state**: `CronList`; in T3, also `t3_pending_request action:list`, `list_thread_pull_requests`, `t3_thread_read` (`pendingRequestCount`, `pendingBackgroundTasks`, last messages, plus `activeRunId` for another thread), `list_scheduled_tasks`, and delegated tasks or background watches in thread history.

Choose **DROP** only when evidence is clear (PR/MR merged/closed, fixed or obsoleted on `<base>`, or superseded by a teammate) and no unshipped local commits remain unaccounted for. Otherwise choose **CONTINUE**.

## 2A. Drop

1. **External actions (gated)**: if our PR/MR or an obsolete issue we opened is still open, do **not** close or comment yet. Propose the exact `gh`/`glab` close command with a one-line reason. If closing in favor of a teammate's *open* PR/MR, leave the shared issue open and propose a short handoff comment on their PR/MR (link ours, ask them to ping if theirs will not merge, no AI attribution). Set marker, keep unsettled, and stop awaiting go-ahead. Once approved, run and verify before continuing below (on failure, report blocker and keep unsettled with `⁉️`).
2. **Clean up**: stop task-started resources strictly by recorded handle: `TaskStop` for task IDs; `kill` on PID after verifying `ps -o cmd= -p "$pid"` matches (confirm `ps -p "$pid"` is empty); `systemctl --user stop <unit>` on task-started `systemd --user` units such as `gld-<port>` (verify `systemctl --user is-active <unit>` is `inactive`; skip units shared with another active thread); recorded temp databases/worktrees and the dropped task's linked worktree if verified merged per the rule below (never the thread's own T3 worktree). Never kill by port, name or pattern (`pkill -f`, `pgrep -f`, `killall`). Leave shared data, unhandled items and user dirty files untouched and note them. In T3, call `unwatch_pull_request` on each PR/MR from `list_thread_pull_requests`.

<!-- include: skills/smart-commit/SKILL.md#merged-worktree-cleanup -->
**Gateless merged worktree cleanup** (no per-turn git gate): first, from inside `<wt>`, confirm `git status --porcelain --ignored` lists only regenerable artifacts (dependencies, caches, build output); if non-regenerable ignored files (such as `.env`, `.scratchpad/`, `.claude/scratchpad/`, or spikes) exist, keep `<wt>` and report them. Then run from the main checkout (never from inside `<wt>`). Allowed only when all hold: target is the merged task's linked worktree in `git worktree list --porcelain` (never the main checkout, never containing the current working directory per `pwd -P` / `git rev-parse --show-toplevel`, never bound to an active thread/run, not `locked`, and on a non-detached `branch refs/heads/<branch>` that is neither `<base>`, the default branch, nor a sliding mainline `main`/`master`/`develop`/`trunk`/`^v\d+$`); when a remote exists, `git fetch <remote>` succeeds (stop on failure) and `<base-ref>` is `<remote>/<base>` (local `<base>` only with no remote); `<wt-head>` (from `git worktree list --porcelain`) is proven merged into `<base-ref>` either by ancestry (`git merge-base --is-ancestor <wt-head> <base-ref>`) or by a forge lookup (stop on failure) confirming a merged PR/MR targeting `<base>` at exact `<wt-head>` (`gh pr view <branch|pr> --json state,baseRefName,headRefOid` with `state == "MERGED"`, `baseRefName == <base>`, `headRefOid == <wt-head>`; or `glab mr view <branch|iid> -F json` with `state == "merged"`, `target_branch == <base>`, `sha`/`diff_refs.head_sha == <wt-head>`). Remove `<wt>` with `git worktree remove <wt>` (never `--force`; it refuses modified, untracked, or locked trees). Then, if `<branch>` is not checked out elsewhere and `git rev-parse refs/heads/<branch>` still equals `<wt-head>`, delete the local branch with `git branch -d <branch>` (falling back to `git branch -D <branch>` only when `<wt-head>` was proven merged above, by ancestry or forge, e.g. squash/rebase merge or a main checkout lagging behind `<remote>/<base>`). Never delete remote branches, unmerged work, or dirty worktrees.
<!-- /include -->
3. **Settle (T3 only)**: confirm no open external action, `pendingRequestCount == 0`, no unanswered question or approval in last messages, no running background/agent work, no uncollected delegated result and no due schedule (unverified items in another thread stay open). If clear: Clear marker (or call `regenerate_title` if the title was only markers), then call `t3_thread_organize action:settle` as the last tool call. Otherwise set marker and list blockers.

## 2B. Continue

1. **Modernize**:
   - Inspect `<base>` changes since divergence for conceptual conflicts (changed APIs, invariants, schemas, deleted/moved paths). If the goal holds but the design no longer fits, stop before rebasing or pushing and note the smallest credible rewrite.
   - Skip rebase and push (note why in the brief) if: the working tree is dirty (never `git stash`, leave user edits untouched), `HEAD` is detached, `<branch>` is `<base>` or the default branch, `thread.branch` is set and differs from `<branch>`, `HEAD..<base>` is empty, `origin/<branch>` exists with non-empty `HEAD..origin/<branch>` or `origin/<branch>..HEAD`, or `origin/<branch>` exists with no open PR/MR of ours (or on a spike).
   - Otherwise rebase in place onto `<base>` (on conflict, run `git rebase --abort` and report it). Verify intent with `git range-diff <base> <pre-sha> HEAD` and run focused checks for the touched area.
   - If `git rev-list --count <base>..HEAD` is `0` after rebase, do not push; switch to **2A. Drop** (gated if PR/MR is open).
   - Auto-push only when all hold: PR/MR is open, authored by us, and its source branch on `origin` matches `<branch>` (not a fork mismatch); `<remote-sha>` is non-empty and equals `<pre-sha>`; no unresolved conceptual conflict; focused checks pass. Push with `git push --force-with-lease=refs/heads/<branch>:<remote-sha> origin HEAD:refs/heads/<branch>`. Never retry with `--force`; if the lease fails, stop and report. With no PR/MR yet (or on a spike): never push.
2. **Marker (T3 only)**: leave unsettled. Set marker if anything waits on the user (dirty tree, branch mismatch, rework, conflict, divergence, red checks, decision, unpushed local branch, unanswered question or approval). Otherwise leave marker cleared (calling `regenerate_title` if the title was only markers).

## Output

Read [templates.md](templates.md) and reply with its Markdown only: no code fence, no prose around it, no commit logs or diff play-by-play, in the user's language, scannable in 15 seconds. Keep blank lines. Every line comes from a live check in this run.
