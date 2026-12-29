# Best-practices audit (v0.1.0)

On 2026-12-06 the repository was checked against a list of common practices for a public, copyable service repo. This page lists each item, what was missing before, and what was done. The hosted workflows and the scheduled Dependabot configuration were later removed. The table reflects the current local checks and identifies the hosted checks that were retired. "Deferred" items have a reason and, where it applies, a pointer to the decision.

## Supply chain

| Item | Before | Now | Status |
| --- | --- | --- | --- |
| Scheduled dependency updates | none | dependency pins are maintained manually | Removed by design |
| CodeQL | none | removed with the hosted workflows; static checks run locally (ruff, strict mypy) | Removed by design |
| Secret scanning | none | gitleaks on the full history as a pre-commit hook and with `make secrets-scan` | Fixed |
| Image scanning | none | Trivy: the API image is gated on fixable HIGH and CRITICAL; the pinned third-party images are reported only (`make scan-images`; [findings](security/scan-findings.md)) | Fixed |
| Python dependency audit | none | pip-audit on the hashed export of `uv.lock` (`make audit-deps`) | Fixed |
| SBOM | none | CycloneDX SBOM with `make sbom` (needs syft) | Fixed |
| GitHub Actions workflows | tags, default token rights | hosted workflows removed | Removed by design |
| SECURITY.md | short | private reporting, scope, response time, practices, links to the threat model and findings | Fixed |
| OpenSSF Scorecard | none | hosted workflow and README badge removed | Removed by design |
| Dependency review on PRs | none | hosted workflow removed. Review dependency bumps and run `make audit-deps` locally | Removed by design |

## Code quality

| Item | Before | Now | Status |
| --- | --- | --- | --- |
| ruff lint and format | yes | unchanged, also in pre-commit | Already in place |
| Strict mypy | yes | unchanged, also in pre-commit | Already in place |
| Coverage threshold | none | unit gate 78 percent (no Docker), full-suite gate 88 percent in both profiles of `make e2e`; current values in [results.md](results.md) | Fixed |
| pre-commit | none | `.pre-commit-config.yaml`: file hygiene, private-key check, ruff, mypy, gitleaks, actionlint; run locally | Fixed |
| Lock file | `uv.lock` | unchanged; Docker and local installs use `--locked` | Already in place |
| Fail-fast typed config | partly | URL schemes, ranges, names and log level validated; exit code 2 with field names only; `make config` prints masked settings | Fixed |

## Runtime

| Item | Before | Now | Status |
| --- | --- | --- | --- |
| Health checks and `depends_on` conditions | health checks on services | plus the API container, which waits for `service_healthy` on Neo4j, Gremlin Server and Keycloak | Fixed |
| Non-root containers | upstream defaults | API image runs as 10001 on a read-only root file system; the Floci Gremlin image runs as `gremlin`; all services drop capabilities and set `no-new-privileges` | Fixed |
| Readiness vs liveness | one `/health` | `/livez` (and `/health`), `/readyz` with per-backend and Keycloak checks ([ADR 0012](adr/0012-api-runtime-hardening.md)) | Fixed |
| Structured errors | FastAPI defaults | one JSON error shape with stable codes and the request ID | Fixed |
| Request IDs in logs | none | `X-Request-ID` in and out, on every JSON log line | Fixed |
| Timeouts and retries | query timeout only | connect, acquisition and query timeouts; bounded retries with backoff; 503 when they run out | Fixed |
| Rate limiting | none | per-subject token bucket on `/ask`, 429 with `Retry-After`; in-process only (documented) | Fixed |
| Graceful shutdown | default | 10 second drain, backends closed, `api stopping` logged; checked by `make e2e` | Fixed |
| OpenTelemetry | none | not added: metrics, JSON logs with request IDs and the audit chain are enough for a one-process local lab ([ADR 0012](adr/0012-api-runtime-hardening.md)) | Deferred |

## Project hygiene

| Item | Before | Now | Status |
| --- | --- | --- | --- |
| CONTRIBUTING, CODE_OF_CONDUCT | yes | CONTRIBUTING now lists the gates and the release steps | Updated |
| CODEOWNERS | none | `.github/CODEOWNERS` | Fixed |
| Issue and PR templates | none | bug and feature forms, private security link, PR checklist | Fixed |
| CHANGELOG | none | Keep a Changelog format, `0.1.0` | Fixed |
| Tag and release | none | `v0.1.0` and `v0.1.1` tags, with GitHub releases from the changelog | Fixed |
| Branch protection on `main` | none | Linear history, no force pushes, no deletion. No status checks are required because no hosted checks run; approving reviews are not required, and the rules are not enforced for administrators (one-maintainer repo) | Fixed |
| FUNDING.yml and Buy Me a Coffee | yes | unchanged | Already in place |
| LICENSE | MIT | unchanged | Already in place |
| README quick start works verbatim | mostly | checked on a fresh clone for both profiles; `make e2e` runs the same steps | Fixed |

## Docs

| Item | Before | Now | Status |
| --- | --- | --- | --- |
| Architecture diagram | yes | adds the API container, `/readyz` and telemetry | Updated |
| Threat model | none | [threat-model.md](threat-model.md): STRIDE for the access layer and the retrieval pivot | Fixed |
| ADRs for new decisions | 0001 to 0010 | [0011](adr/0011-supply-chain-and-ci-gates.md) supply chain checks, [0012](adr/0012-api-runtime-hardening.md) API runtime hardening | Fixed |
| Runbook | none | [runbook.md](runbook.md) | Fixed |
| Real snapshots | terminal pictures drawn from captured text | real terminal recordings with VHS; Neo4j Browser screenshots with readable captions | Fixed |

## Deferred, with reasons

- **OpenTelemetry tracing.** See above and ADR 0012.
- **Upstream image CVEs.** The Neo4j, Gremlin Server and Keycloak images still carry HIGH findings in bundled libraries. On 2026-12-06 the latest official digests were checked on each version line: Neo4j 2026.10.2-community-trixie, Keycloak 26.8.2 (the 26.8.2-3 rebuild shares the same digest) and Gremlin Server 3.8.1 matched the pins used for that scan. Gremlin Server stays on 3.8.1 because that is the TinkerPop line of Neptune 1.5. Reported by the local scan and listed in [security/scan-findings.md](security/scan-findings.md).
- **Real AWS (phase 2).** Deferred at the time of this audit pending approval and a budget. On 2026-12-29, the [live Neptune run](results.md#live-amazon-neptune-database) matched all 343 comparisons. The temporary lab was removed the same day.
- **LocalStack.** Its Neptune emulation needs a paid plan, so Floci is used instead ([ADR 0008](adr/0008-floci-for-local-neptune.md)).
- **Signed container images and releases (cosign, SLSA provenance).** The API image is built locally for scanning and smoke tests only; it is not published, so there is nothing to sign yet.
- **Required approving reviews.** Not turned on. This is a one-maintainer repository, and requiring a review would block the owner's own merges. Scorecard is not run.
