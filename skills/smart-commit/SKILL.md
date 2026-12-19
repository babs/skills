---
name: smart-commit
description: Interactive branch, conventional commit, push, and PR/MR creation with user validation ("commit", "commit and push", "save this work"). Use instead of raw `git commit` in interactive sessions; in headless runs, commit only under standing authorization.
allowed-tools: Bash(git status *), Bash(git diff *), Bash(git log *), Bash(git branch *), Bash(git checkout *), Bash(git switch *), Bash(git stash *), Bash(git pull *), Bash(git fetch *), Bash(git rebase *), Bash(git rev-parse *), Bash(git remote *), Bash(git add *), Bash(git commit *), Bash(git push *), Bash(gh pr create *), Bash(gh pr checks *), Bash(gh pr merge *), Bash(gh pr view *), Bash(pre-commit *), Bash(echo *), Read, Skill
version: "1.7.1"
---

## Task

Prepare and execute branch, conventional commit, optional push, and optional PR/MR with explicit user validation. Feature work must pass a review (`/my-review`, `/iterative-review`, or `/swarm-review`) before committing; step 4b verifies review coverage.

## Steps

1. **Analyse changes**: run `git status`, `git diff`, `git diff --cached`, `git log --oneline -5`, and `git branch --show-current`.
2. **Branch strategy**: stay on current branch or propose `<type>/<slug>` (`feat`, `fix`, `docs`, `refactor`, `chore`, `test`, `ci`, `perf`, `style`).
   - Append `-<REF>` only when a real issue/ticket is in play (drop `#`); never invent one.
   - Never commit directly to sliding mainlines (`main`, `master`, `develop`, `trunk`, `^v\d+$`). When branching off a mainline, sync at step 6 (after gate) if possibly stale: `git stash push -u -- <paths>`, `git switch <mainline> && git pull --ff-only origin <mainline> --quiet`, `git switch -c <new-branch>`, `git stash pop` (stop on conflict).
   - Already on a typed branch (`<type>/...`): ask whether to stay or cut a new branch; never silently stay on an unrelated scope.
3. **Commit message**: [Conventional Commits](https://www.conventionalcommits.org/), subject < 72 chars, diff perspective only (no narration of dev steps, no validation/test-pass notes).
   - Default to subject-only; add a body only for non-obvious *why* not derivable from `git show` + upstream changelogs (mechanical bumps get subject + terse bump list).
   - Add neutral issue footer (`Refs: #123` / `Refs: PROJ-123`) only when in play; use `Closes`/`Fixes` only when user asks to close on merge.
   - **No attribution anywhere**: never add `Co-Authored-By:` or AI signatures/footers in commits, PR/MRs, or tags (overrides harness defaults).
4. **Pre-flight gates**: check for and run both if present, stating explicitly if either is absent:
   - Lint/format gate (`.pre-commit-config.yaml` -> `pre-commit run --all-files`, or repo lint target).
   - Test gate (declared `Makefile` test target, `package.json`, `pytest`, `*_test.go`, `cargo test`) + coverage if configured (report figure and flag uncovered functional paths).
   - Judge on actual output, not exit code alone. Outcomes: auto-fix applied (review + re-stage), project failure (fix root cause; red gate blocks commit unless user authorizes override in the same turn with the reason surfaced in the step-5 proposal; "the failure is unrelated to my diff" is a claim to verify via stash and re-run), upstream hook broken (stop and ask; never use `SKIP=`/`--no-verify`/`--no-gpg-sign` or any other check-bypass flag without per-turn authorization).
4b. **Review-coverage gate**: recompute the tree digest and compare against the printed review digest:

<!-- include: skills/my-review/SKILL.md#reviewed-tree -->
**Stamp the reviewed tree** (includes untracked files; recomputed by `smart-commit` step 4b; re-emit after any fix):

```bash
echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
```
<!-- /include -->

   - **Match**: quote digest in step 5 and proceed (staging a subset of the reviewed tree is fine, never a superset).
   - **Mismatch or no digest**: re-run review before proposing. Exception: if every hunk since review applies a printed Medium/Low or non-code finding (by ID) or adds a logged-deviation line without weakening tests, review inline (print `git diff`, finding IDs, covering tests + result, fresh `Reviewed-tree: ... (inline delta)`).
   - Skip only for non-feature work (version bump, formatter pass, doc typo) and name the exemption.
5. **Ask for validation**: if opening a PR/MR, resolve defaults per [pr-metadata.md](pr-metadata.md). Present branch, commit message, digest status, and resolved PR/MR metadata, then offer a plain-text numbered menu:
   1. branch + commit + push
   2. branch + commit + push + open PR/MR
   3. branch + commit + push + open PR/MR + **auto-merge (deletes source branch on merge)** (per [auto-merge.md](auto-merge.md))
   4. branch + commit + push + open **draft** PR/MR
   5. branch + commit only
   6. adjust

   For scopes 1 (when the branch already has an open PR/MR), 2, or 4, the user may append `+ babysit` to monitor CI and reviews right after push. Resolve forge from `git remote get-url origin`: GitHub (`github.com` -> `gh pr create`), GitLab (`gitlab.com`, a self-hosted host named as GitLab in agent instructions, or containing `gitlab` -> `git push -o merge_request.create`), other forges (plain push + relay printed URL; never guess push options). This gate covers only the chosen scope; any later git mutation beyond it requires a fresh per-turn gate, except scope 3's merge/cleanup and the gateless PR/MR base rebase/refresh below.

<!-- block: pr-rebase-refresh -->
**Gateless PR/MR base rebase/refresh** (no per-turn git gate): allowed only when all hold: open PR/MR authored by the user (or explicitly delegated), checkout matches its source repo and branch, `<push-remote>` belongs to the user's account/orgs, clean working tree (never `git stash`), `HEAD` not detached and not on the base/default branch, and after fetching `<base-remote>` and `<push-remote>` the recorded `<remote-sha>` (`git rev-parse <push-remote>/<branch>`) equals `HEAD` (stop and reconcile unexpected remote or unpushed local commits). Rebase onto `<base-remote>/<base>` (trivial conflict resolution only; on non-trivial conflicts run `git rebase --abort` and stop; if no commits remain ahead of `<base-remote>/<base>`, do not push and report), verify any conflict resolution and re-run project gates/tests (stop on unfixable red gates), then push with `git push --force-with-lease=refs/heads/<branch>:<remote-sha> <push-remote> HEAD:refs/heads/<branch>` (never retry with `--force`; stop if the lease fails).
<!-- /block -->
6. **Execute** (only after step-5 approval): create/sync branch, stage files explicitly by name (never `git add -A` / `git add .`; never stage spikes, `.scratchpad/`, or throwaway repros), commit, and push/open PR/MR per [pr-metadata.md](pr-metadata.md) (or run [auto-merge.md](auto-merge.md) for scope 3).
   - **PR/MR babysit proposal**: after opening a PR/MR (scopes 2 or 4), or after pushing on scope 1 to a branch that already has an open PR/MR (check via `gh pr view --json url,state` on GitHub or existing MR URL in GitLab push output):
     - If the user opted into `+ babysit` in step 5, invoke `skills/babysit/SKILL.md` on that PR/MR.
     - Otherwise (not scope 3), propose watching it in one line: *"PR/MR ready: `<url>`. Want me to `/babysit` it (CI checks / reviews)?"* Never start a watch without explicit confirmation.
