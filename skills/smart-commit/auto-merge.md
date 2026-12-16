# Auto-merge (scope 3)

Assume native server-side auto-merge is off on GitHub. Never merge with a red or still-running pipeline.

## GitLab

Use native push options alongside `-o merge_request.create` (no polling needed):
- `-o merge_request.merge_when_pipeline_succeeds`
- `-o merge_request.remove_source_branch`

## GitHub

1. Open non-draft PR via `gh pr create` with step-5 metadata.
2. Check status via `gh pr checks <n>` (note: exits non-zero both when a check fails and when no checks exist):
   - **Check failed**: stop, leave PR open, report failure, do not merge.
   - **Checks pending**: wait via `skills/babysit/SKILL.md` (or `gh pr checks <n> --watch --fail-fast`), then re-evaluate.
   - **No checks reported**: proceed to merge.
3. On all-green (or no checks), merge and clean up as **separate commands** (never `gh pr merge --delete-branch`, which permission classifiers block). Run each only if the previous succeeded:

   ```bash
   gh pr merge <n> --merge                # honour CLAUDE.md if another merge method is set
   gh pr view <n> --json state -q .state  # confirm MERGED before touching branches
   git switch <default-branch>
   git pull --ff-only origin <default-branch>
   git branch -d <branch>
   git push origin --delete <branch>
   ```

4. If cleanup fails or is refused, the merge still stands: report the leftover branch and exact command instead of retrying variants (`remote ref does not exist` means GitHub auto-deleted it = success).

Scope 3 authorizes merge and branch deletion against your own git gate, never against a tool-level refusal: a denied command stays denied, is handed to the user verbatim, and is never re-run in a disguised form or re-asserted as "the user approved this". On resume after a watch turn, re-check `gh pr checks <n>` before merging; step-5 scope-3 authorization still stands.
