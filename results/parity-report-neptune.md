# Parity report

Generated 2026-12-29T07:59:04+00:00 by lab version 0.1.0. Checker target: Neptune engine 1.5.0.1. Principals from: keycloak.

> Live Amazon Neptune Database queries compared with the local Neo4j baseline. Application timings include document-authorization reads and network round trips. A small synthetic workload is evidence of functional parity, not a performance benchmark.

## Summary

| Measure | Value |
| --- | ---: |
| Questions | 18 |
| Portable as written | 10 |
| Need a rewrite | 6 |
| Blocked in Neptune openCypher | 2 |
| Demo users | 7 |
| Cases compared with the baseline | 343 |
| Cases that matched | 343 |
| Cases that differed | 0 |
| Refusal cases compared | 96 |

## Backends

| Backend | Engine | Matched the baseline |
| --- | --- | ---: |
| `neo4j` | Neo4j/2026.10.2 | baseline |
| `neptune-gremlin` | Amazon Neptune 1.5.0.1.R1 (Gremlin over TLS with IAM) | 119/119 |
| `neptune-opencypher` | Amazon Neptune 1.5.0.1.R1, openCypher Neptune-9.0.20190305-1.0 over HTTPS | 112/112 |
| `neptune-bolt` | Amazon Neptune 1.5.0.1.R1, openCypher Neptune-9.0.20190305-1.0 over Bolt | 112/112 |

## Questions

| ID | Question | Class | Checker findings | Compared on | Matched |
| --- | --- | --- | --- | --- | ---: |
| Q01 | Which documents can I open? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q02 | Who supplies a part? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q03 | Which parts does a vendor supply? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q04 | What is a vendor's risk rating? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q05 | Which parts of a product come from a high-risk vendor? (checked on every hop) | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q06 | What is within two readable hops of an entity? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q07 | How many passages does each readable document have? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q08 | Which vendors have no high risk rating in what I can read? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q09 | Which parts have a readable supplier? (COLLECT subquery) | rewrite | NEP011 | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q10 | Which vendors and parts appear in readable supply facts? (CALL subquery with a scope clause and UNION) | rewrite | NEP002 | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q11 | What is the shortest readable chain between two entities? | blocked | NEP004 | `neptune-gremlin` | 7/7 |
| Q12 | Which readable documents mention a keyword? (full-text index) | rewrite | NEP015 | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q13 | Which readable passages are closest to a query vector? (vector index) | blocked | NEP001 | baseline only | 0/0 |
| Q14 | Show a document field chosen at run time (dynamic property) | rewrite | NEP010 | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q15 | Which readable documents were reviewed since a date? (temporal types) | rewrite | NEP009 | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q16 | Which readable documents were reviewed most recently? (computed LIMIT) | rewrite | NEP008 | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q17 | Which entities share a community with an entity, backed by a readable passage? | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |
| Q18 | Which facts link out from entities in readable passages that mention a keyword? (retrieval pivot) | portable | none | `neptune-gremlin`, `neptune-opencypher`, `neptune-bolt` | 21/21 |

## Answered or refused, per user (baseline `neo4j`)

| ID | alice | bob | carol | dave | erin | frank | gina |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q01 | answered | answered | answered | answered | answered | answered | refused |
| Q02 | answered | answered | refused | refused | answered | answered | refused |
| Q03 | answered | answered | refused | refused | answered | answered | refused |
| Q04 | refused | answered | answered | refused | answered | refused | refused |
| Q05 | refused | answered | answered | refused | answered | refused | refused |
| Q06 | answered | answered | refused | refused | answered | answered | refused |
| Q07 | answered | answered | answered | answered | answered | answered | refused |
| Q08 | answered | refused | refused | answered | answered | answered | refused |
| Q09 | answered | answered | answered | answered | answered | answered | refused |
| Q10 | answered | answered | answered | answered | answered | answered | refused |
| Q11 | refused | refused | refused | refused | refused | answered | refused |
| Q12 | answered | answered | answered | answered | answered | answered | refused |
| Q13 | answered | answered | answered | answered | answered | answered | refused |
| Q14 | answered | answered | answered | answered | answered | answered | refused |
| Q15 | answered | answered | answered | answered | answered | answered | refused |
| Q16 | answered | answered | answered | answered | answered | answered | refused |
| Q17 | answered | answered | answered | answered | answered | answered | refused |
| Q18 | answered | answered | answered | answered | answered | answered | refused |

## Application timing by question

| ID | Backend | Samples | p50 (ms) | p95 (ms) |
| --- | --- | ---: | ---: | ---: |
| Q01 | `neptune-gremlin` | 7 | 91.934 | 136.924 |
| Q01 | `neptune-opencypher` | 7 | 136.468 | 467.996 |
| Q01 | `neptune-bolt` | 7 | 111.315 | 391.091 |
| Q02 | `neptune-gremlin` | 7 | 20.559 | 36.92 |
| Q02 | `neptune-opencypher` | 7 | 106.325 | 131.051 |
| Q02 | `neptune-bolt` | 7 | 61.972 | 109.852 |
| Q03 | `neptune-gremlin` | 7 | 18.807 | 32.081 |
| Q03 | `neptune-opencypher` | 7 | 95.772 | 123.333 |
| Q03 | `neptune-bolt` | 7 | 57.836 | 97.306 |
| Q04 | `neptune-gremlin` | 7 | 17.588 | 20.003 |
| Q04 | `neptune-opencypher` | 7 | 94.605 | 127.757 |
| Q04 | `neptune-bolt` | 7 | 68.257 | 82.112 |
| Q05 | `neptune-gremlin` | 7 | 22.133 | 41.371 |
| Q05 | `neptune-opencypher` | 7 | 113.858 | 313.257 |
| Q05 | `neptune-bolt` | 7 | 88.397 | 136.729 |
| Q06 | `neptune-gremlin` | 7 | 25.835 | 119.048 |
| Q06 | `neptune-opencypher` | 7 | 125.535 | 198.508 |
| Q06 | `neptune-bolt` | 7 | 93.894 | 146.57 |
| Q07 | `neptune-gremlin` | 7 | 18.591 | 65.971 |
| Q07 | `neptune-opencypher` | 7 | 82.667 | 239.434 |
| Q07 | `neptune-bolt` | 7 | 59.578 | 134.435 |
| Q08 | `neptune-gremlin` | 7 | 25.75 | 55.487 |
| Q08 | `neptune-opencypher` | 7 | 111.03 | 182.339 |
| Q08 | `neptune-bolt` | 7 | 95.489 | 141.661 |
| Q09 | `neptune-gremlin` | 7 | 26.204 | 50.589 |
| Q09 | `neptune-opencypher` | 7 | 74.253 | 142.011 |
| Q09 | `neptune-bolt` | 7 | 52.343 | 85.698 |
| Q10 | `neptune-gremlin` | 7 | 28.399 | 52.789 |
| Q10 | `neptune-opencypher` | 7 | 69.534 | 150.123 |
| Q10 | `neptune-bolt` | 7 | 48.184 | 75.152 |
| Q11 | `neptune-gremlin` | 7 | 20.436 | 52.824 |
| Q12 | `neptune-gremlin` | 7 | 15.825 | 32.73 |
| Q12 | `neptune-opencypher` | 7 | 71.389 | 92.343 |
| Q12 | `neptune-bolt` | 7 | 49.506 | 69.579 |
| Q14 | `neptune-gremlin` | 7 | 14.585 | 35.922 |
| Q14 | `neptune-opencypher` | 7 | 60.883 | 123.81 |
| Q14 | `neptune-bolt` | 7 | 45.46 | 55.727 |
| Q15 | `neptune-gremlin` | 7 | 15.505 | 21.836 |
| Q15 | `neptune-opencypher` | 7 | 65.974 | 106.226 |
| Q15 | `neptune-bolt` | 7 | 41.843 | 83.39 |
| Q16 | `neptune-gremlin` | 7 | 15.776 | 48.707 |
| Q16 | `neptune-opencypher` | 7 | 63.166 | 342.461 |
| Q16 | `neptune-bolt` | 7 | 40.355 | 65.834 |
| Q17 | `neptune-gremlin` | 7 | 20.767 | 45.342 |
| Q17 | `neptune-opencypher` | 7 | 73.577 | 100.409 |
| Q17 | `neptune-bolt` | 7 | 50.275 | 76.915 |
| Q18 | `neptune-gremlin` | 7 | 29.484 | 44.397 |
| Q18 | `neptune-opencypher` | 7 | 100.321 | 186.848 |
| Q18 | `neptune-bolt` | 7 | 62.792 | 118.042 |

## Checker findings

- Q09 `NEP011`: EXISTS, COUNT and COLLECT subqueries are outside openCypher 9 and not documented for Neptune. Fix: Use a pattern match with WITH and collect().
- Q10 `NEP002`: Neptune CALL subqueries are read-only and take no scope clause or OPTIONAL. Fix: Import variables with a leading WITH inside CALL { WITH x ... }, or flatten with MATCH, WITH and UNWIND.
- Q11 `NEP004`: shortestPath() and allShortestPaths() are not supported. Fix: Use a Gremlin repeat() path search, or a later Neptune Analytics phase.
- Q12 `NEP015`: The SEARCH clause (Neo4j full-text and vector search, Cypher 25) is not in Neptune's clause list. Fix: Use a CONTAINS filter, or OpenSearch full-text search for ranked results.
- Q13 `NEP001`: CALL of a procedure is not supported (only Neptune's own neptune.read() is). Fix: Rewrite without the procedure, or move it to app code.
- Q14 `NEP010`: Dynamic property access with [] is not supported. Fix: Use CASE over an allowlist of keys.
- Q15 `NEP009`: Date, Duration and other temporal types are not supported. Fix: Store ISO 8601 strings or epoch numbers and compare those.
- Q16 `NEP008`: SKIP and LIMIT must be a literal or a plain parameter. Fix: Compute the number in the app first.

## Notes

- Q04: Legal sees a different rating than risk, because each reads different documents.
- Q06: Uses all(), native on Neptune from engine 1.5.0.0.
- Q08: Uses none(), native on Neptune from engine 1.5.0.0.
- Q11: No shortest path in Neptune openCypher. A Gremlin repeat() search gives the same answer.
- Q12: Neo4j form uses the Cypher 25 SEARCH clause (Neo4j 2026.09+), which replaces the deprecated db.index.fulltext.queryNodes procedure. The rewrite is a substring match, not ranked full-text search. On Neptune, ranked search needs OpenSearch.
- Q13: Neptune Database has no vector index. Vector search is a Neptune Analytics feature, out of scope here.
- Q18: Hybrid retrieval: a keyword seed, then one graph hop. The hop is filtered too, because an allowed seed can link to facts from a denied document. `parity pivot` runs the unfiltered form to show the app layer still blocks the leak.

## Differences

None. Every compared case matched the baseline.
