# Logged deviations

- `skills/babysit/evals.json` (`ambiguous-review-batch`, `external-yagni-pushback`): `[test]` schema and JSON validity verified, behavioral execution `[unverified]` because this repository does not ship an automated LLM eval runner (out of scope for `feat/testing-review-and-sdo`).
- `skills/council-review/SKILL.md` ("2. Dispatch a round"): `[exotic]` when Claude and Codex both hold an open dispute in a cold round, the cold seat cannot answer its own; the next round or **Stuck** covers it.
- `skills/council-review/SKILL.md` ("2. Dispatch a round"): `[speculative]` a code fix raised by the cold seat in the last budgeted round has no confirming round; the exit is **Stuck** and the user decides.
- `skills/swarm-review/SKILL.md` round cap: `[speculative]` the agent after round 2 is cold, so no reviewer that knows the round 2 fixes checks them one by one; it still covers them in the full diff.
- `skills/my-review/template.md`: `[test]` `validate-skills.sh` does not check that the `Invariants` line exists.
- `skills/iterative-review/SKILL.md` ("Fresh review"): `[exotic]` no fallback for `swarm-review` installed without `my-review`; `swarm-review` already requires `my-review` for its triage, evidence and fix rules.
