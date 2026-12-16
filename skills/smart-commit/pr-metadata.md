# PR/MR Metadata

Before step 5, scan loaded agent instructions (`CLAUDE.md`, `AGENTS.md`, user rules) for repo-scoped PR/MR defaults (assignee, labels, draft, base branch) matching `git remote get-url origin`.

- Surface matched values in the step-5 proposal so the user can veto them (e.g. `Assignee: jane.doe (global notes)`). If none match, invent no defaults.
- Apply in step 6 via GitLab `-o merge_request.*` push options (`assign`, `label`, `draft`, `target`, `milestone`, repeated per value) or GitHub `gh pr create` flags (`--assignee`, `--label`, `--draft`, `--base`, `--milestone`).

Always set target/base and title explicitly (and description on multi-commit branches):

- **Target/base**: resolved default branch (`master`/`main`), not whatever remote `HEAD` points to (`-o merge_request.target=<default>` / `--base <default>`).
- **Whole-branch scope**: fresh branch off mainline = 1 commit. Staying on an existing branch: `git fetch origin <default-branch>` and check `git log --oneline --no-merges origin/<default-branch>..HEAD` + the commit being created.
  - **Single commit**: title = commit subject + optional `[REF]` suffix when an issue is in play. Subject-only on GitHub: `gh pr create --fill` (add explicit `--title` if suffixed). Commit with a body: never autofill (72-col wrap renders as ragged hard breaks); pass explicit `--title` and de-wrapped `--body` on GitHub, or `-o merge_request.title=...` and single-line `<br>`-separated shell-quoted `-o merge_request.description=...` on GitLab.
  - **Multiple commits**: never reuse only the latest commit subject. Synthesize a conventional-commit title and full summary across all commits, surfaced in step 5. GitHub: `--title` + markdown bullet `--body`. GitLab: `-o merge_request.title=...` + shell-quoted single-line `-o merge_request.description=...` with `<br>` breaks (push options reject LF; unquoted `<br>` parses as shell redirection).
- **Never hard-wrap PR/MR descriptions**: forges treat single newlines as hard breaks (72-col wrap is for commit messages only).
