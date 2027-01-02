# Threat model: {{PROJECT_NAME}}

## 1. System context

Describe `{{PROJECT_NAME}}` (`{{PROJECT_TAG}}`, commit `{{COMMIT_SHA}}`): language, frameworks, deployment topology, storage/DB layers, external integrations, authentication mechanisms, and multi-node behaviour.

## 2. Assets

| asset | description | sensitivity |
|---|---|---|
| `primary_data` | Core application data, artifacts, or user records | critical |
| `data_integrity_and_durability` | Transactional consistency across DB, blobs/files, indices, caches, and replicas | critical |
| `secrets_and_keys` | Encryption keys, signing keys, DB/API credentials, tokens | critical |
| `auth_and_sessions` | Password hashes, sessions, OAuth/OIDC tokens, MFA secrets | critical |
| `rbac_isolation` | Roles, tenants, permissions, and policy gates | high |
| `internal_network` | Private services and metadata reachable via server egress | high |
| `availability` | Memory, CPU, disk, worker/connection pools, and fault-recovery paths | medium |

## 3. Entry points & trust boundaries

| entry_point | description | trust_boundary | reachable_assets |
|---|---|---|---|
| `Public HTTP / API routes` | Unauthenticated and authenticated API endpoints | remote caller -> auth/authz, input parsing, DB/storage | `primary_data`, `auth_and_sessions`, `rbac_isolation` |
| `Outbound HTTP / integrations` | Server-initiated requests (webhooks, OIDC, proxies) | untrusted URL/upstream -> internal network & parsers | `internal_network`, `secrets_and_keys` |
| `Web UI` | Browser-rendered SPA/templates | browser user -> DOM/XSS, CSRF, open redirect | `auth_and_sessions`, `rbac_isolation` |
| `Build & CI` | Dockerfile, CI workflows, build/release scripts | supply chain -> container image and released artifacts | `secrets_and_keys`, `primary_data` |

## 4. Threats

| id | threat | actor | surface | asset | impact | likelihood | status | controls | evidence |
|---|---|---|---|---|---|---|---|---|---|
| T1 | Auth bypass or privilege escalation | remote_unauth / remote_auth | API & auth middleware | `auth_and_sessions`, `rbac_isolation` | critical | possible | partially_mitigated | Auth/RBAC checks | `src/auth/` |
| T2 | SSRF or outbound credential leak | remote_auth / upstream | Outbound HTTP clients | `internal_network`, `secrets_and_keys` | high | possible | partially_mitigated | SSRF guard / redirect policy | `src/outbound/` |
| T3 | Injection, path traversal, or unsafe parsing | remote_unauth / remote_auth | Input/archive/SQL parsers | `primary_data`, `availability` | critical | possible | partially_mitigated | Parameterized SQL, size/path guards | `src/parsers/` |
| T4 | XSS, CSRF, or clickjacking | remote_unauth | Web UI & HTTP headers | `auth_and_sessions` | high | possible | partially_mitigated | CSP, CSRF check, `nosniff` | `web/src/` |
| T5 | CI/build supply-chain tampering | supply_chain | Workflows, Dockerfile, scripts | `secrets_and_keys`, `primary_data` | high | rare | partially_mitigated | Pinned deps/actions, signing | `.github/workflows/` |
| T6 | Silent data corruption, torn writes, lost updates, or DB/storage divergence | concurrent_writers / crash_recovery | DB transactions, file/blob writes, index/cache rebuilds, replication | `data_integrity_and_durability`, `primary_data` | critical | possible | partially_mitigated | DB transactions, locks, atomic rename, checksums | `src/db/`, `src/storage/` |
| T7 | Cascading outage, hung workers, pool/FD exhaustion, or unrecoverable state on upstream/node faults | upstream_fault / crash_recovery | Outbound clients, schedulers, locks/leases, graceful shutdown | `availability`, `data_integrity_and_durability` | high | possible | partially_mitigated | Timeouts, bounded queues, lock expiry, shutdown hooks | `src/server/`, `src/tasks/` |

## 5. Deprioritized

| threat | reason |
|---|---|
| Volumetric L3/L4/L7 flooding or missing generic rate limits | Out of scope unless a single untrusted request causes unbounded memory/disk/CPU blowup or algorithmic DoS |
| Hostile host operator, compromised DB, or compromised IdP | Trusted in standard self-hosted threat model |
| Documented accepted behaviour in `SECURITY.md` or `docs/` | Out of scope unless a bypass exceeds the documented trade-off |
| Pure code style, missing defense-in-depth with no concrete attack path, outdated dependency versions alone, or test-only defects | Noise; report only concrete, reachable security defects |

## 6. Open questions

- List concrete security invariants to verify during the sweep (e.g., SSRF coverage across every outbound client, consistent path normalization across authz and storage, archive decompression caps).

## 7. Provenance

- mode: bootstrap
- date: {{DATE}}
- target: `{{REPO_PATH}}` @ `{{COMMIT_SHA}}` (`{{PROJECT_TAG}}`)
- inputs: `SECURITY.md`, `Dockerfile`, `.github/workflows/*`, `docs/`, repository source tree
- owner: {{OWNER}}

## 8. Recommended mitigations

| mitigation | threat_ids | closes_class | effort |
|---|---|---|---|
| Fill after synthesis with top structural mitigations | T1 | partial | M |
