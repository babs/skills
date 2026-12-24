---
name: land-and-release
description: Execute end-to-end delivery from commit through merge, release, or prod ("land", "merge the PR/MR", "cut a release", "take it to prod"), or resume when a watched PR goes green on delegated merge work. Not for plain-verb/negated uses ("it will land", "merge these files", a merge conflict, "no land without a go") or commit/push/PR without merge (smart-commit). Unbuilt work goes through ship-feature or implement-loop first.
# ToolSearch: T3 tools are deferred and must be loaded before the first call.
allowed-tools: Bash, Read, Edit, Write, Grep, Glob, Agent, Skill, AskUserQuestion, ToolSearch, mcp__t3-code__unwatch_pull_request
version: "1.3.0"
---

# Land and release

## Inputs

- **Target**: current branch (default), or a PR/MR number or URL.
- **Scope**: the highest rung the user named, from `commit` < `push` < `pr` < `merge` < `release` < `prod`; each implies those below it. "if confident X" caps it by your confidence: below high, stop one rung lower and give the confidence and its reason. Not stated and not inferable: ask once, with your pick and confidence. The user's own delegation rules win.
- **"land", alone or with a rung above `merge`** ("review, commit, land", "land and release"): a voucher to deliver through dev (integration included), lab or local, no scope question. The `live` row joins the run. "land up to the merge" stops at `merge`, and so does "if confident" below high. The project's notes (memory, `CLAUDE.md`, `AGENTS.md`) name the environment or change the scope. Production only when the user names it or the notes say "land" reaches it. A merge or tag that itself deploys production counts as production: stop before it and give the command. Ask once, before anything else, only if something is deployed and the deploy path (Preflight 3) and the notes do not show where. Nothing deployed and no local instance, or only staging, preprod or production: merge, no question, and give the deploy command if there is one.

## Preflight

1. Forge from `git remote get-url origin`: `gh` for GitHub, `glab` for GitLab.
2. Review: the current tree passed `/my-review`, `/iterative-review` or `/swarm-review`. Not reviewed: run one now. Fix or log findings per `skills/my-review/SKILL.md` ("Triage"), and re-review after a Critical/High fix in code. Copy the logged deviations into the PR description. A finding needing the user's decision blocks the run. Never call a tree ready without a review.
3. Read the repo's conventions, one line each, reused below:
   - merge method: repo settings or `git log --merges` on the default branch
   - release mechanism: release-please, goreleaser, tag-triggered workflow, `chore(release)` commits, CHANGELOG
   - deploy path: ArgoCD app, CI deploy job, compose, local instance (a running process of this repo: `ps -eo pid,lstart,cmd | grep -F "$(git rev-parse --show-toplevel)"`, ignoring shell wrappers and the grep itself), none
4. A sibling skill is missing (single-skill install): use any equivalent review skill, commit directly under Rules, and watch with `gh pr checks --watch` in the background.

## Rungs

Run in order and stop after the scope rung. Three rungs ride along: `issues` belongs to `merge`, `live` to a "land" order, and `cleanup` runs at the end of every run.

| Rung | Do | Proof it is reached |
|---|---|---|
| commit | dirty tree: commit via `/smart-commit`, except work left out under Rules. This order answers its branch and scope questions (scope 5, branch+commit) with no prompt; its gates still run | `git status` clean, apart from that work |
| push | push the branch | remote branch = local `HEAD` |
| pr | open the PR/MR, not draft, assignee per the user's instructions, `Closes #N` for linked issues | PR/MR URL |
| ci | a minute after the later of the PR opening and the last push (one `sleep 60; <read>` with Bash `run_in_background`, not in the foreground), read its checks. Any reported: `/babysit` the PR, one watcher per PR. None reported: nothing to wait for | every required check green; none required: every check green; no checks: nothing to wait for |
| merge | repo's merge method, delete the remote branch | state `merged` |
| issues | each linked issue closed, with a comment naming the merge | `gh issue view N --json state` / `glab issue view N` |
| release | the repo's mechanism. Semver from conventional commits since the last tag | tag/release exists, its workflow is green, artifacts published. A release that deploys by itself: the version read live |
| live | "land" only: get the merged commit running on that environment by its path (restart a local instance). Run `release` first only if the path needs a tag. An instance hosting this session is not restarted: give the command | version read there. A version that does not change per commit: process start time after the merge, and the merged commit checked out |
| prod | the deploy path: Argo bump, manual prod job, promotion | running version = released version, read live: pod image tag, version endpoint, `/healthz` |
| cleanup | always: unwatch the PR, this run's scratchpad files, test artifacts, test servers it started. A delivered instance stays. Once merged only: for a linked worktree, remove it and its local branch per the rule below; for in-place work, switch to `<base>`, `git pull --ff-only`, then delete the local branch (`git branch -d <branch>`, or `-D` only after exact-SHA merge proof). Unmerged or left-out work is never deleted, and its worktree stays | none of them left, except any worktree kept and reported per the rule below (`git worktree list`, `git branch`, `ss -ltn`) |

<!-- include: skills/smart-commit/SKILL.md#merged-worktree-cleanup -->
**Gateless merged worktree cleanup** (no per-turn git gate): first, from inside `<wt>`, confirm `git status --porcelain --ignored` lists only regenerable artifacts (dependencies, caches, build output); if non-regenerable ignored files (such as `.env`, `.scratchpad/`, `.claude/scratchpad/`, or spikes) exist, keep `<wt>` and report them. Then run from the main checkout (never from inside `<wt>`). Allowed only when all hold: target is the merged task's linked worktree in `git worktree list --porcelain` (never the main checkout, never containing the current working directory per `pwd -P` / `git rev-parse --show-toplevel`, never bound to an active thread/run, not `locked`, and on a non-detached `branch refs/heads/<branch>` that is neither `<base>`, the default branch, nor a sliding mainline `main`/`master`/`develop`/`trunk`/`^v\d+$`); when a remote exists, `git fetch <remote>` succeeds (stop on failure) and `<base-ref>` is `<remote>/<base>` (local `<base>` only with no remote); `<wt-head>` (from `git worktree list --porcelain`) is proven merged into `<base-ref>` either by ancestry (`git merge-base --is-ancestor <wt-head> <base-ref>`) or by a forge lookup (stop on failure) confirming a merged PR/MR targeting `<base>` at exact `<wt-head>` (`gh pr view <branch|pr> --json state,baseRefName,headRefOid` with `state == "MERGED"`, `baseRefName == <base>`, `headRefOid == <wt-head>`; or `glab mr view <branch|iid> -F json` with `state == "merged"`, `target_branch == <base>`, `sha`/`diff_refs.head_sha == <wt-head>`). Remove `<wt>` with `git worktree remove <wt>` (never `--force`; it refuses modified, untracked, or locked trees). Then, if `<branch>` is not checked out elsewhere and `git rev-parse refs/heads/<branch>` still equals `<wt-head>`, delete the local branch with `git branch -d <branch>` (falling back to `git branch -D <branch>` only when `<wt-head>` was proven merged above, by ancestry or forge, e.g. squash/rebase merge or a main checkout lagging behind `<remote>/<base>`). Never delete remote branches, unmerged work, or dirty worktrees.
<!-- /include -->

**Red CI or failed rollout**: read the failing job or pod log and fix the root cause. A flaky test gets fixed, never retried until green. Review the fix, push, watch again. It becomes a blocker only when the fix needs the user's decision.

## Rules

- Inside the scope: no proposals, no re-asking. The delegation is the go for every git mutation it implies.
- A delegation covers the work the user asked to ship and what shipping it takes (review and CI fixes). Unrequested or exploratory work in the tree stays uncommitted: say so in the final message.
- A spike is never committed or pushed to the project, whatever the scope. It stays out of git: say so in the final message.
- Before the first push, read the owner from `git remote get-url --push <remote>`, never from the remote's name. Not the user and not an org they belong to (`gh api user/memberships/orgs/<owner>`; GitLab: the namespaces in the user's instructions): ask.
- Public remote: before each push, scan `git log -p <base>..HEAD` and the PR and release text for private names, internal hosts and IPs, and remove them first.
- Stop only on a real blocker: CI or a rollout you cannot fix, a refused command, a trade-off the user owns, a push target outside the user's account and orgs.
- Above the scope rung: stop and give the exact next command.
- Several PRs: one watcher each, merge in dependency order.
- Silent during the run. The final message is 3 to 5 lines: the highest rung reached and its proof (URL, version seen live). Never say "done" on an intermediate rung.

## Example

"merge if confident and release" on a branch with an open PR: scope = `release` at high confidence, else `merge`. Babysit, merge, close issues, tag `v1.4.0`, watch the release workflow. Report the PR URL, tag and workflow run. Prod is not in scope, so give the prod command.
