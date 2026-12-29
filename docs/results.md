# Proof of concept results

[Live Amazon Neptune](#live-amazon-neptune-database) matched **343 of 343** supported comparisons on December 29, 2026. The two local profiles below exercise a different set of backends. They use TinkerGraph for Gremlin and Neo4j for the openCypher rewrites.

## The short answer

Local results from December 29, 2026 cover 18 questions and seven users.

| Suite | Passed | Skipped | Coverage | Parity matches | Refusals |
| --- | ---: | ---: | ---: | ---: | ---: |
| Offline | 166 | 0 | 80.79% | — | — |
| Default stack | 222 | 15 | 88.87% | [161/161](../results/parity-report.md) | 42 |
| Neptune emulator | 237 | 0 | 88.98% | [280/280](../results/parity-report-neptune-local.md) | 78 |

All three suites finished without warnings. The offline suite selects 166 tests and leaves out 71 integration tests. The default stack skips 15 tests that require Floci. All 15 run with `PROFILE=neptune-local`.

One comparison covers one question, one user and one backend. A match requires the same status, answer and citations as Neo4j. Matching refusals count toward the total. The emulator repeats the 161 default comparisons and adds 119, so the two totals overlap.

| Local profile | Case data | Pivot checks | Raw rows citing restricted documents | Restricted citations after filtering |
| --- | --- | ---: | ---: | ---: |
| Default | [JSON](../results/parity-report.json) | [21](../results/pivot-probe.json) | 24 | 0 |
| Emulator | [JSON](../results/parity-report-neptune-local.json) | [28](../results/pivot-probe-neptune-local.json) | 32 | 0 |

The checker targets Neptune `1.5.0.1`. Of 18 questions, 10 are portable, six need rewrites and two are blocked in openCypher. See the [per-question breakdown](#per-question) and the [live parser results](#what-the-writer-accepted).

## Method

Run the [local checks](../README.md#local-checks) from the repository root. The offline coverage minimum is 78%. Each full suite must reach 88%.

> Both end-to-end commands run `make reset` first. Back up any local data you want to keep before removing the lab volumes.

```bash
uv sync --locked
make check
make lint unit
make e2e
make e2e PROFILE=neptune-local
```

Each end-to-end run starts a fresh stack, seeds the graph, runs lint and the full suite, then generates the parity and retrieval reports. It verifies the audit chain, checks the HTTP API and stops the stack. The offline suite runs separately. See the [runbook](runbook.md) for the container API smoke test.

The runner uses verified Keycloak groups for seven demo users. It compares each supported query with the Neo4j baseline. The 15 checker rules (NEP001–NEP015) flag potential incompatibilities. Only the [live run](#live-amazon-neptune-database) tested the queries on Neptune Database.

## Environment and versions

The December 29 local runs used Linux x86-64, Python 3.12.3, uv 0.14.0 and pytest 9.2.0. [Compose](../docker-compose.yml) runs Neo4j 2026.10.2, Keycloak 26.8.4 and Gremlin Server 3.8.1. The optional profile adds Floci 2.7.0. Both Gremlin paths use the [same patched image](security/scan-findings.md#runtime-images).

## Per question

These counts come from the [emulator report](../results/parity-report-neptune-local.md). The last column counts matches across all supported comparison backends for seven users.

| ID | Question | Class | Rule | Compared on (neptune-local profile) | Matched |
| --- | --- | --- | --- | --- | ---: |
| Q01 | Which documents can I open? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q02 | Who supplies a part? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q03 | Which parts does a vendor supply? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q04 | What is a vendor's risk rating? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q05 | Which parts of a product come from a high-risk vendor? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q06 | What is within two readable hops of an entity? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q07 | How many passages does each readable document have? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q08 | Which vendors have no high risk rating in what I can read? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q09 | Which parts have a readable supplier? | rewrite | NEP011 (COLLECT subquery) | `neo4j-opencypher`, `gremlin`, `neptune-local` | 21/21 |
| Q10 | Which vendors and parts appear in readable supply facts? | rewrite | NEP002 (CALL scope clause, with UNION) | `neo4j-opencypher`, `gremlin`, `neptune-local` | 21/21 |
| Q11 | What is the shortest readable chain between two entities? | blocked | NEP004 (shortestPath) | `gremlin`, `neptune-local` | 14/14 |
| Q12 | Which readable documents mention a keyword? | rewrite | NEP015 (SEARCH clause) | `neo4j-opencypher`, `gremlin`, `neptune-local` | 21/21 |
| Q13 | Which readable passages are closest to a query vector? | blocked | NEP001 (vector index procedure) | baseline only | — |
| Q14 | Show a document field chosen at run time | rewrite | NEP010 (dynamic property) | `neo4j-opencypher`, `gremlin`, `neptune-local` | 21/21 |
| Q15 | Which readable documents were reviewed since a date? | rewrite | NEP009 (temporal types) | `neo4j-opencypher`, `gremlin`, `neptune-local` | 21/21 |
| Q16 | Which readable documents were reviewed most recently? | rewrite | NEP008 (computed LIMIT) | `neo4j-opencypher`, `gremlin`, `neptune-local` | 21/21 |
| Q17 | Which entities share a community with an entity, backed by a readable passage? | portable | | `gremlin`, `neptune-local` | 14/14 |
| Q18 | Which facts link out from entities in readable passages that mention a keyword? (retrieval pivot) | portable | | `gremlin`, `neptune-local` | 14/14 |

Q11 has a Gremlin path search but no openCypher implementation. Q13 runs only on the Neo4j baseline, so it contributes zero comparisons in both local profiles and on the live writer.

### Q12 on the Neo4j 2026.10 SEARCH clause

The Neo4j baseline for Q12 now uses the Cypher 25 `SEARCH` clause instead of the older full-text procedure:

```cypher
MATCH (node:Passage)
  SEARCH node IN (FULLTEXT INDEX passage_text FOR $term LIMIT 50)
MATCH (d:Document)-[:HAS_PASSAGE]->(node)
WHERE d.id IN $docs
RETURN d.title AS answer, [node.id] AS citations
```

It runs on the lab’s Neo4j 2026.10.2 image because the default database language there is Cypher 25. The same text fails if it is prefixed with `CYPHER 5`. `SEARCH` is not in Neptune's openCypher clause list, so the new rule NEP015 flags it and Q12 stays a rewrite. The openCypher form (`toLower(p.text) CONTAINS toLower($term)`) and the Gremlin form are unchanged, and both still match the baseline.

## Per backend

| Backend | Engine | Default matches | Emulator profile matches |
| --- | --- | ---: | ---: |
| `neo4j` | Neo4j 2026.10.2 | Baseline | Baseline |
| `neo4j-opencypher` | Six rewrites on Neo4j | 42/42 | 42/42 |
| `gremlin` | Gremlin Server 3.8.1 | 119/119 | 119/119 |
| `neptune-local` | Floci 2.7.0 with Gremlin Server 3.8.1 | Disabled | 119/119 |

The [December 5 laptop measurements](local-neptune-options.md#results-on-this-machine) describe an older configuration. Use the tables here to compare correctness. They do not measure production latency.

## Access control

Every question goes through the same deny-by-default layer. The app reads the user's groups from a verified Keycloak token, works out the readable documents from the graph's own `Group -CAN_READ-> Document` edges, passes them into the query as `$docs`, and then drops any row whose citations point outside that set.

- **gina (no groups)** was refused on every question, on every backend, in both profiles. In the API capture she gets `"status": "refused"` with the same message any refusal gets.
- **No token** gives HTTP 401 before any graph work.
- **Refusal parity.** 42 refusal cases (default) and 78 (neptune-local) were compared across backends, and all matched the baseline.
- **Metrics.** `parity_denials_total{reason="no_groups"}` and `parity_denials_total{reason="invalid_token"}` count both kinds of refusal. `parity_citations_blocked_total` stayed at zero for the product questions, because every hop already honors `$docs`.

### Retrieval-pivot leak test

A retrieval pivot is the classic graph RAG leak: a keyword match lands in a passage the user may read, the graph then hops through an entity that passage mentions, and the hop reaches a fact that only a denied document supports. The lab tests it two ways.

- **Q18** is the product form. It filters both the seed passage and the hop by `$docs`, so it never reads denied evidence.
- **P01** (`parity pivot`, not part of the product question set) is the same pattern with the hop filter left out on purpose, so the raw query does reach denied facts. The probe then runs those rows through `DocumentAuthorizer.filter_rows` and counts what is left.

Results, the same on every backend:

| User | Raw rows | Rows citing a denied document | Denied documents seen in raw rows | Kept after the access layer | Denied citations after the access layer |
| --- | ---: | ---: | --- | ---: | ---: |
| alice | 13 | 2 | D-003, D-004 | 6 | 0 |
| bob | 13 | 1 | D-004 | 7 | 0 |
| carol | 8 | 2 | D-001, D-004 | 4 | 0 |
| dave | 8 | 1 | D-001 | 5 | 0 |
| erin | 13 | 1 | D-004 | 7 | 0 |
| frank | 13 | 1 | D-003 | 7 | 0 |
| gina | 0 | 0 | none (refused before the query) | 0 | 0 |

The default run checks three backends for seven users. The emulator adds a fourth backend and seven checks. The probe fails if it finds no restricted citations in the unfiltered rows or if any survive filtering. See the [offline test](../tests/unit/test_pivot.py), [stack test](../tests/integration/test_retrieval_pivot.py) and [emulator test](../tests/integration/test_neptune_local.py).

## Snapshots

### December 6 snapshots

The original recordings show the earlier Apple silicon setup with Python 3.12.9, Keycloak 26.8.2 and Floci 2.6.0. Those runs had 151 offline passes (79.83%), 207 default passes with 15 skips (89.41%) and 222 emulator passes (89.55%). The local parity totals were already 161/161 and 280/280. The current local report pairs come from the December 29 rerun.

The terminal pictures are real terminal recordings made with [VHS](https://github.com/charmbracelet/vhs) 0.12.1 on the test Mac. Each tape in [`docs/tapes/`](tapes/) types the commands into a real shell, runs them against the running stack, and saves an animated GIF plus a PNG of the last frame. Some tapes pipe output through `tail` or `grep` to fit the window; nothing is edited afterwards. Re-record any of them with `vhs docs/tapes/<name>.tape`. The Neo4j Browser pictures are real browser screenshots of the lab's Neo4j instance, taken with headless Chromium through [`scripts/snapshots/neo4j-browser.js`](../scripts/snapshots/neo4j-browser.js), with readable captions set per label (passage ID, document title, entity name). Tokens and passwords never appear in them.

| Picture | What it shows |
| --- | --- |
| [`terminal-test-run.gif`](images/terminal-test-run.gif) ([png](images/terminal-test-run.png)) | `make lint` and `make test` with the coverage gate, default profile |
| [`terminal-parity-report.gif`](images/terminal-parity-report.gif) ([png](images/terminal-parity-report.png)) | `make seed` and `make report`, default profile |
| [`terminal-pivot-probe.gif`](images/terminal-pivot-probe.gif) ([png](images/terminal-pivot-probe.png)) | `make pivot`, default profile |
| [`terminal-audit-verify.gif`](images/terminal-audit-verify.gif) ([png](images/terminal-audit-verify.png)) | `make audit-verify` |
| [`api-ask-allowed-vs-denied.gif`](images/api-ask-allowed-vs-denied.gif) ([png](images/api-ask-allowed-vs-denied.png)) | `make serve` in the background, then `make api-smoke`: `/readyz`, alice answered, gina refused, no token 401 |
| [`prometheus-metrics.png`](images/prometheus-metrics.png) | `/metrics` after the smoke test: asks by status, denials by reason, query time, HTTP requests by route and code |
| [`neptune-local-floci-run.gif`](images/neptune-local-floci-run.gif) ([png](images/neptune-local-floci-run.png)) | `make up`, `seed`, `test`, `report` and `pivot` with `PROFILE=neptune-local`, from a stopped stack |
| [`neo4j-browser-graph.png`](images/neo4j-browser-graph.png) | Neo4j Browser: the seeded graph, zoomed to fit (32 nodes, 57 relationships, groups hidden) |
| [`neo4j-browser-pivot-path.png`](images/neo4j-browser-pivot-path.png) | Neo4j Browser: the pivot paths out of passage D-001-P1, all 7 nodes, with captions |

## Known gaps in the local profiles

- **Local emulation.** Neither local profile uses a real Neptune cluster. Floci emulates the management API and the SigV4 handshake, but it does not check signatures, serve TLS, serve the `neptunedata` API, or serve openCypher over HTTPS. See [local-neptune-options.md](local-neptune-options.md).
- **Local openCypher.** Both local profiles run the Neptune-ready openCypher text on Neo4j. Neo4j accepts things Neptune rejects, so a match there shows the rewrite gives the right answer, not that Neptune accepts it.
- **Undocumented features.** We found no AWS text that lists or rejects EXISTS, COUNT and COLLECT subqueries, or UNION inside a `CALL { ... }` subquery. The lab uses rewrites for both. See the live parser probes below.
- **Timing.** This small synthetic graph measures correctness. It cannot predict production throughput.
- **Vector search (Q13)** has no local Neptune form.

## Live Amazon Neptune Database

On 2026-12-29, we compared the same synthetic dataset on Neo4j 2026.10.2 and an IAM-authenticated Neptune Database writer running `1.5.0.1.R1`. Each comparison covers one question, one Keycloak user and one Neptune transport. All **343 distinct comparisons** matched, including 96 cases where access was refused. There were no query errors.

| Transport | Questions × users | Matched |
| --- | ---: | ---: |
| Gremlin over secure WebSocket | 17 × 7 | 119/119 |
| openCypher over HTTPS | 16 × 7 | 112/112 |
| openCypher over Bolt | 16 × 7 | 112/112 |

The catalog has 18 questions. Only Gremlin covers Q11 on Neptune. Q13 uses a vector procedure with no Neptune Database implementation in the lab. The totals exclude unsupported combinations.

### What the writer accepted

- **Q09.** The original query and the individual `EXISTS`, `COUNT` and `COLLECT` subquery probes each returned `MalformedQueryException`. The rewritten query matched on both openCypher transports.
- **Q10.** The `CALL { ... UNION ... }` probe without a scope clause returned seven rows. This establishes parser acceptance for that form. The parity matrix exercised the existing rewrite.
- **Authorization.** The unsigned Gremlin connection received HTTP 403. Across 21 retrieval checks, the unfiltered queries returned 24 rows citing a denied document. Zero denied citations remained after filtering. The application audit chain verified all 469 entries.

The [report](../results/parity-report-neptune.md) includes per-question p50 and p95 application times, including authorization reads and network round trips. This small synthetic run tests correctness. It cannot predict production throughput or latency.

[Case results](../results/parity-report-neptune.json) · [Writer status, parser responses and access checks](../results/phase2-evidence.json) · [Run setup, costs and cleanup](neptune-phase2.md)
