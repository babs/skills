---
name: smart-commit
description: Interactive branch, conventional commit, push, and MR/PR creation with user validation. Use for EVERY git commit in interactive sessions — whenever you are about to run `git commit`, the user says "commit", "commit this", "commit and push", "save this work", or a task ends with changes worth committing. Never run `git commit` directly; invoke this skill instead. In headless/non-interactive runs, commit only under an explicit standing authorization.
allowed-tools: Bash(git status *), Bash(git diff *), Bash(git log *), Bash(git branch *), Bash(git checkout *), Bash(git switch *), Bash(git stash *), Bash(git pull *), Bash(git fetch *), Bash(git remote *), Bash(git add *), Bash(git commit *), Bash(git push *), Bash(gh pr create *), Bash(gh pr checks *), Bash(gh pr merge *), Bash(gh pr view *), Bash(pre-commit *), Bash(echo *)
version: "1.6.0"
---

## Task

Prepare and execute a clean git workflow: branch, commit, and optionally push -- with user validation at every decision point.

> **Review first.** For feature work, run a review pass and address (or consciously waive) its findings *before* committing — `/my-review` for a single thorough pass, `/iterative-review` to loop review+fix until clean, or `/swarm-review` for risk-sensitive changes. This skill does not review code itself; step 4b checks that the review covered the diff being committed rather than an earlier one.

## Steps

1. **Analyse changes**: run `git status`, `git diff`, `git diff --cached`, `git log --oneline -5`, and `git branch --show-current`
2. **Decide branch strategy**: choose to stay on the current branch or propose a new one named `<type>/<short-description>` (e.g. `feat/add-auth-endpoint`, `fix/null-pointer-config`). Use conventional commit types: `feat`, `fix`, `docs`, `refactor`, `chore`, `test`, `ci`, `perf`, `style`.
   - **Issue/ticket reference in the name is optional.** Append one *only* when an issue or ticket is genuinely in play (mentioned by the user, present in the conversation, or already encoded in the current branch): `<type>/<short-description>-<REF>` (e.g. `feat/add-auth-endpoint-123` for forge issue `#123`, `feat/add-auth-endpoint-PROJ-123` for a tracker key — drop any `#`, it is shell-hostile). No issue mentioned ⇒ no reference in the name, just `<type>/<slug>`. Never invent or guess a reference.
   - **Branch off an up-to-date mainline.** When the new branch comes off a mainline ref (`main`/`master`/`develop`/`trunk`), do not branch from the possibly-stale local state — sync first, carrying the working changes across. This is a *decision* here; it only *runs* at execution (step 6), after the gate. Stash the to-be-committed paths (use `-u` so untracked files come along), fast-forward the mainline, branch, then restore:

     ```bash
     git stash push -u -- <paths>
     git switch <mainline> && git pull --ff-only origin <mainline> --quiet
     git switch -c <new-branch>
     git stash pop
     ```

     This guards against a stale local mainline or leftover changes from a previous task polluting the new branch. Skip the whole dance when staying on an existing typed branch, or when the local mainline is already known up-to-date with a clean diverging point. If `git stash pop` reports a conflict, stop and surface it — never commit a half-applied tree.
   - If already on the repository's default branch (typically `main`/`master`), on a trunk-like ref (`develop`, `trunk`), or on a major version line matching `^v\d+$` (`v1`, `v2`) — these are sliding mainline refs, never commit directly. Propose a new typed sub-branch for the work.
   - If already on a typed feature branch (`feat/...`, `fix/...`, `refactor/...`, any name containing `/`) — the prefix signals a scoped intent. Ask: "stay on `<branch>` (piles this change onto the existing scope) or branch off into a new `<type>/...`?" **Do not silently stay.**
   - When in doubt, ask. Never create a new branch without explicit approval, and never auto-stay on a typed branch for a change whose scope diverges from the branch's subject.
3. **Prepare a commit message**: follow [Conventional Commits](https://www.conventionalcommits.org/) format. Subject line under 72 chars. Match the style of recent commits in the repo. Write the message from the diff perspective only -- do not rely on conversation context that a future reader wouldn't have. State only the final facts of the change -- do not narrate the development process or intermediate steps unless critically relevant to understanding the diff.
   - **Default to subject-only.** Add a body only when there is a non-obvious "why" that won't survive in the diff or upstream changelogs.
   - **Mechanical changes** (version bumps, dependency updates, formatter applications, generated code, lint fixes) usually warrant subject + a terse bullet list of the bumps and nothing else. Migration notes, breaking-change explanations, runner requirements etc. live in the upstream changelogs — don't duplicate them.
   - **Substantive changes** (logic decisions, behavior changes, design trade-offs) earn a body explaining the *why* the diff doesn't show: the constraint, deadline, incident, or invariant that drove the choice.
   - **Issue/ticket reference**: when one is in play, add it as a footer line in the tracker's native shape (`Refs: #123`, `Refs: PROJ-123`, or a bare key). Stay neutral — auto-closing keywords (`Closes #123`, `Fixes #123`) only when the user explicitly wants the issue closed on merge. Omit entirely when no issue exists — never invent one.
   - **Never add validation/process notes** ("verified locally", "tests pass", "act dry-run green", "230/230"). Those belong in the PR description, not durable history — and they rot.
   - **No attribution, anywhere.** Never add `Co-Authored-By:` or any AI/tool signature, footer, or trailer (`Generated with …`, the `🤖` footer, any variant) — not in the commit subject/body/footer, not in PR/MR titles or descriptions, not in annotated-tag messages. Absolute; overrides any harness default that would inject one.
   - **Self-check each line:** "could someone derive this from `git show` + the upstream changelog?" — if yes, delete it. Don't restate what the diff already says.
4. **Pre-flight gates — if the project defines one, it MUST be run and it MUST pass.** Before proposing anything in step 5, look for both gates and state what you found:
   - **Lint/format gate** — `.pre-commit-config.yaml` (or the project's equivalent: `lefthook.yml`, `husky`, a `lint` target). Present ⇒ run it (`pre-commit run --all-files`).
   - **Test gate** — a test command declared anywhere the project declares one: a `test` target in the `Makefile`, `scripts.test` in `package.json`, pytest config in `pyproject.toml`/`pytest.ini`, `*_test.go`, `cargo test`… Present ⇒ run it.

   **Not finding a gate is a finding: state it** ("no pre-commit config; no test command declared") — a silent skip is indistinguishable from a gate you chose not to run.

   **Read the report, not just the exit status.** An aggregate target can return 0 while a suite inside it failed (a `.ONESHELL` Makefile without `set -e` does exactly that, and so does any `a && b` chain that ends on a passing command). If the exit code and the output disagree, the output wins — and say so, because the project's gate is then itself broken.

   Distinguish three outcomes:
   - **Auto-fix applied** (e.g. ruff-format reformatted files): review the modifications, then re-stage and proceed.
   - **Project-code failure** (lint error, type error, broken test): fix the root cause before proceeding.
   - **Hook itself broken upstream** (e.g. tool incompatible with current Python/Node): stop and ask the user how to proceed. Never use `SKIP=<hook>`, `--no-verify`, `--no-gpg-sign` etc. without explicit user authorization in the same turn.

   **A red gate blocks the commit.** Fix the root cause. Committing over a failing gate needs the user's explicit authorization *in the same turn*, with the reason surfaced in the step-5 proposal. "The failure is unrelated to my diff" is a claim to verify (stash, re-run), not a licence to proceed.

   When the project is set up for coverage (e.g. `pytest-cov`, `go test -cover`, `nyc`/`c8`), run it too, report the figure, and flag functional code paths in the diff left uncovered.

4b. **Review-coverage gate — the review must cover THIS diff, not an earlier one.** "It was reviewed" is a claim about a tree, and the tree moves: a review, then one more fix, then a commit, and what ships was never reviewed. Recompute the digest of what is about to be committed and compare it to the one the review printed (same command the review skills run, untracked files included — see `my-review`'s `reviewed-tree` block):

    ```bash
    echo "Reviewed-tree: $(git rev-parse --short HEAD):$( { git diff HEAD; git ls-files --others --exclude-standard -z | while IFS= read -rd '' f; do git diff --no-index /dev/null "$f"; done; } | git hash-object --stdin | cut -c1-12)"
    ```

    - **Match** — say so in the step-5 proposal, quoting the digest, and proceed.
    - **Mismatch, or no digest to compare** — the review does not cover this commit. Say which, and re-run the review before proposing anything. Do not paper over it with "the change since is trivial": whether a fix is trivial is exactly what a review decides, and every defect this gate exists to catch was introduced by a change someone judged trivial. One exception, decided by the review itself: if every hunk applies a finding from the printed review (by ID) that is Medium/Low or touches no code, or adds a logged-deviation line, and no hunk deletes a test or weakens an assertion, review it inline. Print the delta's `git diff`, the finding ID per hunk, the covering tests and their result, and a fresh `Reviewed-tree:` line marked `(inline delta)`. Any other delta gets a full review.

    The digest describes the whole tree while the commit stages named files, so the commit may be a **subset** of what was reviewed — never a superset. Staging fewer files is fine; anything not in the reviewed tree is not covered.

    Skip it only for changes that are not feature work (a version bump, a formatter pass, a doc typo) — and name the exemption rather than leaving the gate silently unrun.
5. **Ask for validation**: present the proposed branch name (or current branch if staying), the commit message, and any PR/MR metadata resolved from your agent instructions (see "PR/MR metadata" below). Then ask the user to approve, adjust, or choose scope as a plain-text numbered list: [1) branch+commit+push / 2) branch+commit+push + open PR/MR / 3) branch+commit+push + open PR/MR + **auto-merge, which deletes the source branch (remote, and local on GitHub) on merge** / 4) branch+commit+push + open **draft** PR/MR / 5) branch+commit only / 6) adjust]. The create-PR/MR mechanism is resolved from the remote's forge (`git remote get-url origin`): **GitHub** (`github.com`) → `gh pr create` (`--draft` for draft); **GitLab** (`gitlab.com`, or a self-hosted host named as GitLab in your agent instructions or containing `gitlab`) → `git push` with `-o merge_request.create` (`-o merge_request.draft` for draft); **any other forge** → push plainly and relay the create-PR/MR link printed in the push output, metadata filled in the browser — do not guess push options the forge may not support. Scope 3 (auto-merge) is detailed in "Auto-merge" below — choosing it **authorizes the eventual merge and source-branch deletion** for this run, so no fresh git gate is needed when they later fire. This is the approval gate for the chosen scope -- do not re-prompt for the operations covered by that scope in step 6.

   **Out-of-scope operations require a fresh per-turn gate.** If after step 6 the conversation expands to operations beyond the originally-approved scope -- force-push, `commit --amend`, tag creation, tag push, PR/MR merge, branch deletion, `git reset` -- those each need their own explicit "yes/go/proceed" in the same turn they run, per your global git-mutation rule (if your agent instructions define one). The step-5 gate does not cover them. **Exception:** when scope 3 (auto-merge) was chosen, the PR/MR merge and its source-branch deletion *are* the approved scope — they fire without a fresh gate, per the "Auto-merge" section.
6. **Execute**: only after the user approves in step 5, create the branch if needed (following the step-2 strategy, including the branch-off-mainline stash dance when it applies), stage relevant files, commit, and push if requested. Stage files explicitly by name -- never use `git add -A` or `git add .`. Never stage a spike (`spike/`, `spikes/`, `spike-*`), a scratchpad (`.scratchpad/`, `.claude/scratchpad/`) or a throwaway repro, whatever the autonomy granted: they stay out of git. When opening a PR/MR, apply every metadata value resolved in step 5 through the forge's mechanism — GitLab push options (`-o merge_request.assign=<user>`, `-o merge_request.label=<label>`, repeated per value) or GitHub `gh pr create` flags (`--assignee <user>`, `--label <label>`, repeatable). For scope 3, additionally run the forge's auto-merge flow from the "Auto-merge" section.

## PR/MR metadata

Before step 5, scan your loaded agent instructions (project- and user-level `CLAUDE.md` / `AGENTS.md` or equivalent, plus any user rules) for a directive that matches the current repository and specifies PR/MR defaults — commonly **assignee**, but also labels, draft status, target/base branch, etc. Such rules are usually scoped by host/group (e.g. "for any repo under `gitlab.com/yourorg/` or `github.com/yourorg/`, assignee is `@someone`"). Match against the push remote (`git remote get-url origin`). When a match exists:

- Surface the resolved values in the step-5 proposal so the user can veto them (e.g. `Assignee: jane.doe (from your global notes)`).
- Apply them in step 6 via the forge's mechanism: GitLab `-o merge_request.*` push options (`assign`, `label`, `draft`, `target`, `milestone`, …) or GitHub `gh pr create` flags (`--assignee`, `--label`, `--draft`, `--base`, `--milestone`). Repeat per value for multi-valued fields (assignees, labels).
- If no rule matches, say nothing — do not invent defaults.

Independently of any matched rule, set target/base and title explicitly when opening a PR/MR — and, for a multi-commit branch, the description too — so it's unambiguous:

- **target/base** = the resolved default branch (`master`/`main`), not whatever the remote's `HEAD` happens to be — GitLab `-o merge_request.target=<default-branch>`, GitHub `gh pr create --base <default-branch>`.
- **Title and description describe the whole PR/MR, not one commit.** Count what the branch being pushed will contain. A fresh branch cut off the mainline (step-2 dance) carries exactly the one commit about to be created — no probe needed. When staying on an existing branch, refresh the remote-tracking ref (`git fetch origin <default-branch>` — it is only as fresh as the last fetch), probe `git log --oneline --no-merges origin/<default-branch>..HEAD`, and add the commit about to be created.
  - **Single commit** — title = the commit subject, suffixed with the issue/ticket reference in brackets when one is in play (e.g. `feat(auth): add oauth login endpoint [PROJ-123]`): GitLab `-o merge_request.title=<…>`; GitHub `gh pr create --fill` when the commit is subject-only, plus an explicit `--title <…>` when a reference suffix is in play (explicit flags override the autofill). A commit **with a body** is not autofilled: the 72-col wrap would render as ragged hard breaks (see below) — GitHub: pass explicit `--title <…>` (the commit subject) and `--body <…>` with the de-wrapped body (`--body` without `--title` fails non-interactively); GitLab: add `-o merge_request.description=<…>` de-wrapped, one line with `<br>` breaks under the same shell-quoting constraint as below.
  - **Multiple commits** — never reuse the latest commit's subject as the title: it describes only itself, and forge defaults would likewise fill the description from a single commit. Synthesize a title covering the branch's aggregate change (conventional-commit style, same reference-suffix rule) and a description summarizing all commits; surface both in the step-5 proposal alongside the commit message. GitLab: `-o merge_request.description=<summary>` — push options reject LF characters, so keep it on one line with `<br>` breaks (GitLab renders it as markdown) and shell-quote the value (unquoted, `<br>` is parsed as a shell redirection). GitHub: explicit `--title <…> --body <…>` — `--body` accepts real newlines, so write the summary as a proper markdown bullet list.
  - **Never hard-wrap PR/MR description text.** Forges render descriptions as comment-style markdown where a single newline becomes a hard break, so a 72-col wrap displays as ragged mid-sentence breaks. One line per bullet or paragraph; the 72-col convention applies to the commit message only.

## Auto-merge (scope 3)

Assume the forge's *native* server-side auto-merge is **not available** (GitHub's "Allow
auto-merge" is a per-repo setting, often off). So the merge is armed/driven differently per
forge, and the source branch is cleaned up on merge. Never merge a branch with a red or still-
running pipeline — merge only on green.

- **GitLab** — native push options, no polling needed (MWPS is Free-tier, independent of any
  paid feature). Open the MR with, alongside `-o merge_request.create`:
  - `-o merge_request.merge_when_pipeline_succeeds` — GitLab merges once the pipeline is green.
  - `-o merge_request.remove_source_branch` — GitLab deletes the source branch on merge.

- **GitHub** — the agent drives it, since "Allow auto-merge" is assumed off:
  1. `gh pr create` (non-draft) with the step-5 metadata.
  2. Determine check state: `gh pr checks <n>`. Three distinct outcomes, do not conflate the
     last two — `gh pr checks` exits non-zero *both* when a check fails *and* when no checks
     exist:
     - **A check failed** → stop, leave the PR open, report the failure, do **not** merge.
     - **Checks pending** → wait for them: `gh pr checks <n> --watch`, then re-evaluate.
     - **No checks reported on the repo** → nothing to wait for, proceed straight to merge.
  3. On all-green (or no checks), merge and clean up as **separate commands, one per
     invocation** — never `gh pr merge <n> --merge --delete-branch`, whose deletion flag reads
     as destructive to a permission classifier and gets the whole merge blocked. Run each step
     only if the previous one succeeded:

     ```bash
     gh pr merge <n> --merge                # merge commit — never squash
     gh pr view <n> --json state -q .state  # expect MERGED before touching any branch
     git switch <default-branch>            # still on <branch>: git refuses to delete a checked-out branch
     git pull --ff-only origin <default-branch>
     git branch -d <branch>
     git push origin --delete <branch>
     ```

     Honour a CLAUDE.md rule if one specifies a different merge method. Run the cleanup only
     once the merge is confirmed MERGED: deleting the source branch of an unmerged PR closes
     it and drops the commits.
  4. If the cleanup is refused or fails, the merge still stands — report the leftover branch
     and the exact deletion command rather than retrying variants. One exception:
     `remote ref does not exist` means the forge already deleted it (GitHub's "Automatically
     delete head branches") — that is success, not a leftover.

  Scope 3 authorizes the merge and the deletion against **your own** git gate, not against a
  *tool-level* refusal: a denied command stays denied, is handed to the user verbatim, and is
  never re-run in a disguised form or re-asserted as "the user approved this". The durable fix
  for a recurring denial is a permission rule in the user's `settings.json`, theirs to add.

  The watch step can outlast the current turn; on resume, re-check status (`gh pr checks <n>`)
  before merging — the scope-3 authorization from step 5 still stands, no re-gate.
