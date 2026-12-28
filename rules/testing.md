---
paths: **/*.test.*,**/*.spec.*,**/*_test.*,**/*_spec.*,**/test_*,**/test/**,**/tests/**,**/__tests__/**
---

# Testing Guidelines (language-agnostic)

## Name the break

- **State the bug a test catches before writing it**: wrong branch, missing side effect, wrong argument, boundary case, or broken contract.
- **No change detectors**: if only an intentional decision (constant value, exact wording, private layout) can fail a test, test the consumer-visible behavior that depends on that decision instead.
- **Derive expectations independently**: use literals or hand-checked fixtures (table-driven with literal `want` values). Never compute `expected` with the function or helper under test; mirror assertions pass on broken code.
- **Behavior, not source text**: run scripts, configs, and CLIs against controlled inputs and assert exit codes, outputs, or side effects. Do not grep source text unless enforcing a static contract gate.
- **Test your boundary, not the framework**: assert the route registered, query emitted, or payload produced, not upstream framework dispatch. Trivial constructors, getters, constants, and pass-throughs earn tests only when they validate, normalize, default, derive, or cause side effects.

## Exercise the real thing

- **Never assert on a mock alone**: an assertion that passes because a mock is present and fails when unmocked tests the mock, not production code; unmock or delete it.
- **Mock at the slow or external boundary**: before mocking a dependency, list its side effects, keep every side effect the test relies on real, and mock only the slow or external layer below it.
- **Mirror real schemas completely**: mock responses include every documented field downstream code may read; partial stubs pass unit tests while integration breaks.
- **Make doubles specific**: assert contract arguments, call counts, and ordering with distinct fixtures per branch (success, error, malformed); a catch-all fake verifies nothing.
- **No test-only code in production**: helpers and cleanup hooks called only from tests belong in test utilities, never on production classes or modules.
- **Drop complex mocks**: when mock setup outgrows the test logic, replace the unit test with an integration test using real components.

## Verification & mutation check

- **Scope bounds the deliverable, never verification**: run the project's full test suite before marking work done, even when the task names one file. Name every red test in the report, including pre-existing ones; omitting a visible failure falsifies the report.
- **Mutation check before closing**: list realistic mutations of the production code (wrong constant or argument, wrong branch, dropped side effect, empty/default return, missing validation on empty/nil/zero/unauthorized/malformed input); break the riskiest one in a throwaway copy and watch a test fail, and report unexecuted checks as reasoned, not verified.
