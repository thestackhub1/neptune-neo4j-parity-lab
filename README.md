# Neo4j to Amazon Neptune parity lab

Can a graph application move from Neo4j to Amazon Neptune Database and still give each user the same answers, cite the same sources and refuse the same requests?

This lab tests **18 questions across seven user accounts** on a synthetic supply chain graph. Run the portability checker without Docker, compare backends locally, or reproduce the live comparison on a private Neptune writer.

[Quick start](#quick-start) · [Live results](#live-results) · [Local results](#local-results) · [Architecture](#architecture) · [Query catalog](#query-catalog) · [Local checks](#local-checks) · [Documentation](#documentation)

## Live results

**343 of 343 supported comparisons matched Neo4j, including 96 refusals.** On December 29, 2026, we tested Neo4j `2026.10.2` against Amazon Neptune Database `1.5.0.1.R1`. Each comparison uses one question, one user and one connection method.

| Neptune connection | Questions × users | Matches |
| --- | ---: | ---: |
| Gremlin over secure WebSocket | 17 × 7 | 119/119 |
| openCypher over HTTPS | 16 × 7 | 112/112 |
| openCypher over Bolt | 16 × 7 | 112/112 |

**Why 343?** Only Gremlin implements the shortest-path question (Q11) on Neptune. The vector search question (Q13) has no Neptune implementation in this lab. Unsupported combinations are excluded. The run measures correctness on this dataset. Production latency and throughput need separate tests.

[Full report](results/parity-report-neptune.md) · [Case data](results/parity-report-neptune.json) · [Engine and access checks](results/phase2-evidence.json) · [Method and limitations](docs/results.md#live-amazon-neptune-database)

## Local results

The [December 29, 2026 test run](https://github.com/thestackhub1/neptune-neo4j-parity-lab/pull/31) finished with **zero warnings**. The default stack skips 15 tests that require the Neptune emulator.

| Suite | Passed | Skipped | Coverage | Parity matches | Refusals |
| --- | ---: | ---: | ---: | ---: | ---: |
| Offline | 166 | 0 | 80.78% | — | — |
| Default stack | 222 | 15 | 88.86% | [161/161](results/parity-report.json) | 42 |
| Neptune emulator | 237 | 0 | 88.98% | [280/280](results/parity-report-neptune-local.json) | 78 |

The emulator run includes the 161 default comparisons and adds 119. The match totals include cases where both backends refused the request. See [local checks](#local-checks) to reproduce these results.

## Quick start

Use Python 3.12, [uv](https://docs.astral.sh/uv/), Bash and GNU Make. The local stack also needs Docker with Compose v2 or later. No AWS account is needed for the local examples.

### 1. Check query portability

```bash
git clone https://github.com/thestackhub1/neptune-neo4j-parity-lab.git
cd neptune-neo4j-parity-lab
uv sync --locked
make check
```

The checker classifies the original Cypher queries against Neptune `1.5.0.1`. Expect **10 portable, 6 requiring a rewrite and 2 blocked in openCypher**. This step runs without starting a database.

### 2. Ask the same question as two users

```bash
make up
make seed
uv run --locked parity ask --user carol --question Q04 --backend gremlin
uv run --locked parity ask --user alice --question Q04 --backend gremlin
```

Q04 asks for a vendor’s risk rating. Carol belongs to Legal and can read the supporting document. Her response has status `answered` and includes citations. Alice belongs to Procurement and gets `refused`. Switching databases must preserve both outcomes.

### 3. Compare every supported case

```bash
make report
make pivot
make audit-verify
make down
```

Open [the Markdown report](results/parity-report.md) or inspect [the JSON results](results/parity-report.json). The default profile compares 119 Gremlin cases and 42 openCypher rewrite cases with Neo4j. The expected result is **161 matches and zero differences**. The pivot check follows links from readable passages and counts citations to restricted documents before and after filtering.

> [!TIP]
> `make up` creates a gitignored `.env` with random demo passwords on first use. `make down` keeps the Neo4j volume. Use `make reset` only when you want to delete the lab’s volumes.

## Architecture

The CLI, HTTP API and parity runner share the same [answer service](src/parity_lab/service.py). A match requires the same status, answer text and citations as the Neo4j baseline.

```mermaid
flowchart TB
    Client["CLI · API · Parity runner"] --> Ask["AskService"]
    Identity["Keycloak · verified groups"] --> Ask
    Ask --> Access["Resolve readable documents"]
    Access -->|No readable documents| Refuse["Refuse"]
    Access -->|Allowed document IDs| Query["Run the selected query"]
    Query --> Ref["Neo4j baseline"]
    Query --> Local["Local adapters<br/>openCypher · Gremlin · Floci"]
    Query --> Cloud["Amazon Neptune<br/>Gremlin · HTTPS · Bolt"]
    Ref --> Check["Check every citation"]
    Local --> Check
    Cloud --> Check
    Check --> Output["Cited answer or refusal"]
    classDef service fill:#eaf2ff,stroke:#5276a7,color:#173353
    classDef policy fill:#e3f5ef,stroke:#357b68,color:#143e35
    classDef backend fill:#f1edff,stroke:#7965ac,color:#3d3064
    class Client,Identity,Ask,Query service
    class Access,Check,Output,Refuse policy
    class Ref,Local,Cloud backend
```

1. **Authorize.** The [document policy](src/parity_lab/authorization.py) follows `CAN_READ` edges from the user’s groups. A user with no groups or no readable documents receives a refusal before the query runs.
2. **Query.** Each backend limits traversal to the readable documents. The service drops rows with missing citations or a citation outside that set. If no valid answer remains, it returns the same refusal.
3. **Compare.** The [parity runner](src/parity_lab/parity.py) compares each supported result with Neo4j. The audit log records identifiers and decisions without storing answer text or access tokens.

In the [live retrieval check](docs/results.md#live-amazon-neptune-database), 24 unfiltered rows cited a restricted document. **Zero restricted citations remained** after the access check.

<details>
<summary>Backend selection and extension points</summary>

Run `make backends` to see which backends are registered and enabled. The [entry points](pyproject.toml) connect each adapter to the application. The [ports](src/parity_lab/ports.py) define the interfaces, and the [contract tests](tests/contract/) exercise shared behavior.

| Backend | Where the query runs |
| --- | --- |
| `neo4j` | Original Cypher on the local Neo4j baseline |
| `neo4j-opencypher` | Six openCypher rewrites on the same Neo4j instance |
| `gremlin` | TinkerGraph on Apache TinkerPop Gremlin Server 3.8.1 |
| `neptune-local` | The same Gremlin image behind Floci’s local Neptune API |
| `memory` | In-process Python reference for offline tests |
| `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | Private Neptune writer in the opt-in AWS run |

See [the backend design decision](docs/adr/0007-ports-adapters-and-backend-registry.md) for the implementation boundaries.

</details>

## Query catalog

The checker flags query forms that may need attention. The engine run tests the chosen implementation. For example, Neptune rejected the original Q09 subquery, but the rewrite matched Neo4j for all seven users over both HTTPS and Bolt.

<details>
<summary>All 18 questions and their openCypher classifications</summary>

| ID | Question | Class on Neptune 1.5 | Why |
| --- | --- | --- | --- |
| Q01 | Which documents can I open? | portable | — |
| Q02 | Who supplies a part? | portable | — |
| Q03 | Which parts does a vendor supply? | portable | — |
| Q04 | What is a vendor's risk rating? | portable | — |
| Q05 | Which parts of a product come from a high-risk vendor? | portable | Check access on every hop |
| Q06 | What is within two readable hops of an entity? | portable | — |
| Q07 | How many passages does each readable document have? | portable | — |
| Q08 | Which vendors have no high risk rating in what I can read? | portable | — |
| Q09 | Which parts have a readable supplier? | rewrite | `COLLECT` and `EXISTS` subqueries |
| Q10 | Which vendors and parts appear in readable supply facts? | rewrite | `CALL` with a scope clause and `UNION` |
| Q11 | What is the shortest readable chain between two entities? | blocked | `shortestPath` (Gremlin only on Neptune) |
| Q12 | Which readable documents mention a keyword? | rewrite | Neo4j `SEARCH` clause on a full-text index (NEP015) |
| Q13 | Which readable passages are closest to a query vector? | blocked | Vector index procedure |
| Q14 | Show a document field chosen at run time | rewrite | Dynamic property access |
| Q15 | Which readable documents were reviewed since a date? | rewrite | Temporal types |
| Q16 | Which readable documents were reviewed most recently? | rewrite | Computed `LIMIT` |
| Q17 | Which entities share a community with an entity? | portable | — |
| Q18 | Which facts link out from entities in readable passages that mention a keyword? | portable | Check access when following a link |

The [per-user matrix](results/parity-report-neptune.md) covers Alice (Procurement), Bob (Risk), Carol (Legal), Dave (Finance), Erin (Procurement and Risk), Frank (Procurement and Finance) and Gina (no groups).

</details>

## Run options

### Local Neptune emulator

Floci starts a Gremlin container through the host Docker socket. Use this profile on a trusted development machine. It exercises cluster management and a signed connection, but Floci does not verify AWS signatures or implement the live openCypher endpoints.

```bash
make up PROFILE=neptune-local
make seed PROFILE=neptune-local
make report PROFILE=neptune-local
make down
```

The emulator adds 119 comparisons, bringing the [local total to 280](results/parity-report-neptune-local.md). See [emulation limits](docs/local-neptune-options.md).

### HTTP API

```bash
make api-up
make seed
make api-smoke API_URL=http://127.0.0.1:28090
make down
```

The smoke test checks readiness, a cited answer, a refusal and HTTP 401 for a request without a token. To run on the host, start the seeded stack with `make up` and `make seed`, run `make serve`, then run `make api-smoke` in a second terminal. Stop the server with Ctrl+C and run `make down`.

<details>
<summary>Local endpoints and troubleshooting</summary>

| Service | Default ports on 127.0.0.1 |
| --- | --- |
| Neo4j HTTP and Bolt | 27474 and 27687 |
| Gremlin Server | 28182 |
| Keycloak | 28080 |
| API | 8090 on the host or 28090 in Docker |
| Floci and its Neptune proxy | 24566 and 8182–8184 |

Use `GET /livez` for liveness, `GET /readyz` for readiness and `GET /metrics` for Prometheus metrics. See the [environment template](.env.example) and [runbook](docs/runbook.md). The demo realm uses a development-only [password grant](docs/adr/0006-dev-only-password-grant.md).

</details>

### Live Amazon Neptune Database

AWS resources incur charges. Review the [Phase 2 runbook](docs/neptune-phase2.md) before starting. It covers cost estimates, private network access, IAM permissions, seeding and validation. Use the [Terraform teardown checklist](infra/terraform/README.md#teardown) even if a check fails.

## Local checks

Run checks from the repository root. The project uses local Make targets and pre-commit hooks. No hosted runner is required.

| Command | What it checks |
| --- | --- |
| `make lint unit` | Ruff, formatting, strict mypy and offline tests with a 78% coverage minimum |
| `make test` | Full suite against a running, seeded stack with an 88% coverage minimum |
| `make audit-deps secrets-scan` | Locked Python packages and Git history, staged and unstaged changes |
| `make scan-images` | All five Compose runtime images, including the Gremlin image shared with Floci |
| `make sbom` | CycloneDX inventory at `var/sbom.cdx.json` |
| `make pre-commit` | All pre-commit hooks across tracked files |

Install Gitleaks, Trivy and Syft for the secret, image and SBOM checks. The image check fails on a scanner error or any HIGH or CRITICAL finding with an available fix. See the [dated scan report](docs/security/scan-findings.md) for scope and versions.

> [!WARNING]
> Both end-to-end commands below start with `make reset`. They delete this lab’s Docker volumes before rebuilding the stack.

```bash
make e2e
make e2e PROFILE=neptune-local
```

For earlier test counts and coverage, see the [December 6 snapshots](docs/results.md#the-short-answer).

## Documentation

| If you want to… | Start here |
| --- | --- |
| Review evidence and limitations | [Results](docs/results.md) · [Live report](results/parity-report-neptune.md) · [Snapshots](docs/results.md#snapshots) |
| Understand the design | [Decision records](docs/adr/) · [Threat model](docs/threat-model.md) · [API hardening](docs/adr/0012-api-runtime-hardening.md) |
| Operate the lab | [Troubleshooting](docs/runbook.md) · [AWS setup](docs/neptune-phase2.md) · [Terraform](infra/terraform/README.md) |
| Review project practices | [Best-practices audit](docs/best-practices-audit.md) · [Security policy](SECURITY.md) · [Changelog](CHANGELOG.md) |

<details>
<summary>See the lab in action</summary>

**Local parity report**

![Seeding the graph and generating the local parity report](docs/images/terminal-parity-report.gif)

**A cited answer, a refusal and a request without a token**

![API smoke test for three access outcomes](docs/images/api-ask-allowed-vs-denied.gif)

**Why the access check matters**

A user can read passage `D-001-P1` without having permission to read every fact connected to Sensor-Y and Orion Ltd. Each fact needs its own supporting document.

![Neo4j Browser showing the paths from passage D-001-P1](docs/images/neo4j-browser-pivot-path.png)

![Restricted citations before and after filtering](docs/images/terminal-pivot-probe.gif)

**Local Neptune emulator**

![Floci profile from startup through the access check](docs/images/neptune-local-floci-run.gif)

The [VHS tapes](docs/tapes/) and [Neo4j screenshot script](scripts/snapshots/neo4j-browser.js) reproduce the recordings and graph views.

</details>

## Contributing

**[Arti Shinde](https://github.com/thestackhub1)** · Author and maintainer

Read the [contribution guide](CONTRIBUTING.md) and [code of conduct](CODE_OF_CONDUCT.md) before opening a pull request. Report security issues through the [security policy](SECURITY.md).

## Support

[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-support-yellow?logo=buymeacoffee)](https://buymeacoffee.com/santoshshin)

## License

[MIT License](LICENSE). Neo4j, Amazon Neptune, Apache TinkerPop and Keycloak are trademarks of their owners. This project is not affiliated with them.
