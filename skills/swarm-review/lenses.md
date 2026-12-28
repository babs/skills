# Swarm Review Lenses

| Lens | Stance (include verbatim in prompt) | Focus |
|---|---|---|
| **security** | *"Assume an adversary reads this code looking for ways to abuse it. What's the cheapest exploit?"* | Input validation, injection (SQL/cmd/template/XSS), authn/authz, secrets in code/logs, crypto misuse, SSRF, deserialization, touched dependency CVEs, least-privilege regressions, externally settable debug/trace/feature toggles (query, cookie, header, env, CLI flag, remote config: who sets them, what they unlock). Map to OWASP Top 10 / API Top 10, CWE IDs, ASVS depth |
| **resiliency** | *"Assume this runs at 3 AM during a partial outage. What fails first, and does failure stay contained?"* | Error handling, retry/backoff, timeouts, idempotency, partial failures, resource cleanup, circuit breakers, graceful degradation, races/concurrency, blast radius, process-wide state ownership (class static, module global, thread-local, singleton, ambient context: save and restore, never force) |
| **code-quality** | *"Assume a tired teammate inherits this in 6 months. Where will they stumble?"* | Readability, complexity, duplication, dead code, naming, idioms, simplicity, abstraction fit, comments stating non-derivable constraints (rationale belongs in commit body; flag comment walls) |
| **functional** | *"Assume the spec/ticket is what users actually need. Does the code do that, or something adjacent?"* | Solves stated problem, edge cases, off-by-one, boundary conditions, regressions in adjacent features, empty/null/large inputs |
| **documentation** | *"Assume the only thing a new user has is the docs. Can they succeed?"* | README, ADRs, OpenAPI/API specs, CLI `--help`, constraint comments, CHANGELOG, migration notes; accuracy against new code |
| **global-coherence** | *"Assume the repo already has the utilities and patterns this needs. Did the author find them, or build a parallel one?"* | Architectural fit, naming/module conventions, no parallel utilities, layering, small public surface |
| **tests-coverage** | *"Assume someone refactors this next sprint without reading the tests. Will the tests catch the breakage?"* | New paths and edge cases tested, error-path coverage, deterministic/fast tests, no over-mocking (no mirror assertions, change detectors, mock-only assertions, partial stubs, or test-only prod methods), regression tests for bug fixes, plus the testing rule when its path is passed |

The combined `code-quality+coherence` agent receives both stances and checklists and tags findings `[lens:code-quality+coherence]`.
