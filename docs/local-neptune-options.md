# Running Neptune locally: what works on a laptop

The lab runs locally without an AWS account. The default profile compares Neo4j with a standalone Gremlin server and six openCypher rewrites. The optional `neptune-local` profile adds Floci 2.7.0 and the same Gremlin Server 3.8.1 image behind its proxy.

Run `make up PROFILE=neptune-local`, `make seed PROFILE=neptune-local` and `make report PROFILE=neptune-local`. Finish with `make down`. Floci needs the host Docker socket, so use a trusted development machine.

The [December 29 emulator report](../results/parity-report-neptune-local.md) records 280/280 matches, including 78 refusals. This includes all 161 default comparisons. Only the [live writer](results.md#live-amazon-neptune-database) tested Neptune Database itself.

## Summary

The comparison below records the December 5, 2026 evaluation on an Apple M1 Pro with 16 GB RAM and Docker Desktop. Both Floci modes used 2.6.0 for that evaluation. LocalStack was reviewed from its documentation.

| Option | Started here? | Gremlin over WebSocket | openCypher over HTTPS | Neptune management API (boto3 `neptune`) | Neptune data API (boto3 `neptunedata`) | IAM (SigV4) checked | Engine underneath | Cost |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TinkerPop Gremlin Server 3.8.1 (`gremlin` backend) | Yes | Yes, `ws://` (no TLS) | No | No | No | No | TinkerGraph, in memory | Free (Apache 2.0) |
| Floci 2.6.0, Neptune with `db-type=gremlin` (`neptune-local` backend) | Yes | Yes, `ws://` through Floci's proxy (no TLS) | No | Yes: create, describe, modify, delete clusters and instances, tags | No (`/status`, `/openCypher` and HTTP `/gremlin` do not answer) | No: signed headers pass through unchecked | Any Gremlin Server image; we use our 3.8.1 TinkerGraph image | Free (MIT) |
| Floci 2.6.0, Neptune with `db-type=neo4j` | Yes | No | No: openCypher over **Bolt**, with Neo4j's full Cypher (Neptune's limits are not enforced) | Yes | No | No | Neo4j (we used 2026.10.2) | Free (MIT) |
| Neptune graph-notebook 5.3.0 pointed at the local endpoint | Yes (client only, no Jupyter UI started) | `%%gremlin` works against both Gremlin Server and Floci | `%%oc` does not: it needs Neptune's HTTPS endpoint | n/a | `%status` hangs: no `/status` endpoint | n/a | n/a | Free (Apache 2.0) |
| LocalStack Neptune | Not tried: needs a paid plan, and no LocalStack token is set up on this machine | Yes, `ws://` | Not documented | Yes (56 of 70 operations) | Not documented | Yes, with `LOCALSTACK_ENFORCE_IAM=1` (Gremlin actions, engine 1.3.2.0 and later) | Gremlin Server, TinkerPop up to 3.7.2 (engines up to 1.4.3.0) | Ultimate plan, about $89 per license per month billed annually (Neptune is not in Hobby or Base) |

We chose Gremlin mode because it exercises cluster discovery through an emulated Neptune management API and runs the same TinkerPop version as the standalone server.

## Results on this machine

`make report PROFILE=neptune-local` ran all 18 questions for all 7 demo users with real Keycloak tokens (2026-12-05):

| Backend | Matched the Neo4j baseline | Average query time (local, not a benchmark) |
| --- | ---: | ---: |
| `gremlin` (Gremlin Server) | 119 of 119 | 2.5 ms |
| `neptune-local` (Floci) | 119 of 119 | 4.2 ms |
| `neo4j-opencypher` (rewrites only) | 42 of 42 | 4.2 ms |

Both Gremlin paths ran the same traversals on TinkerGraph. Floci also exercised `DescribeDBClusters` and the SigV4-signed handshake. The local profile accepts an unsigned connection. The [live IAM check](../results/phase2-evidence.json) returned HTTP 403 for that request.

Memory use while idle, from `docker stats`: Floci itself about 60 to 90 MiB, and the Gremlin Server it starts for the cluster about 310 to 410 MiB. Floci started in under a second; a new cluster was ready in about 25 seconds (most of it Gremlin Server start-up).

## Fidelity gaps (all local options)

- **Transport.** The local Gremlin connections use `ws://`. The [live comparison](results.md#live-amazon-neptune-database) used secure WebSockets, HTTPS and Bolt with TLS.
- **No openCypher endpoint.** Neptune serves openCypher over HTTPS (`/openCypher`) and Bolt. No free option emulates it. Floci's `neo4j` mode is plain Neo4j, so it accepts Cypher that Neptune rejects (for example `shortestPath`). The lab covers openCypher with the static checker plus the `neo4j-opencypher` backend instead.
- **No data API.** `neptunedata` calls (engine status, query status, bulk loader, openCypher and Gremlin over HTTP) are not served by Floci or Gremlin Server.
- **IAM.** The local integration test checks that the signed handshake works. Floci does not enforce IAM signatures.
- **Engine behavior.** TinkerGraph is not Neptune's storage engine. Query plans, transaction semantics, `evaluationTimeout` handling, limits on result size and request size, and performance all differ. Neptune-specific Gremlin extensions and query hints are not available.
- **Floci's spawned containers** are started by Floci, not by our compose file, so our hardening (dropped capabilities, memory limits) does not apply to them, and Floci needs the Docker socket. Keep the profile on a development machine and run `make down` when you are done.

## How the lab builds Floci

[Compose](../docker-compose.yml) builds [Floci](../deploy/floci/Dockerfile) and configures `FLOCI_SERVICES_NEPTUNE_DEFAULT_IMAGE` to use `parity-lab/neptune-gremlin:3.8.1`. The standalone service and the cluster created by Floci share this [Gremlin build](../deploy/floci/Dockerfile.gremlin), including the string ID settings and package fixes. See the [runtime checks](security/scan-findings.md) and [Floci service documentation](https://floci.io/floci/services/neptune/).

## LocalStack: what it would add

LocalStack documents Neptune with Gremlin only, engine versions up to 1.4.3.0 (TinkerPop 3.7.2), and IAM enforcement for Gremlin queries. That last point is the one real gain over Floci, but the engine line is older than the 1.5 / TinkerPop 3.8 line this lab targets, and it needs the Ultimate plan (or a verified student plan). To try it later: put a LocalStack auth token in your shell (never in this repo), start LocalStack with `LOCALSTACK_ENFORCE_IAM=1`, and point `PARITY_FLOCI_URL` at its endpoint; the `neptune-local` backend uses only standard `neptune` API calls. This was not tried.

## Pointing graph-notebook at the local endpoint

```bash
uv run --no-project --python 3.11 --with graph-notebook jupyter notebook   # in a scratch folder
```

Then in a notebook cell (the client calls were tested here; the notebook UI itself was not opened):

```
%%graph_notebook_config
{"host": "localhost", "port": 8182, "ssl": false, "auth_mode": "DEFAULT", "aws_region": "us-east-1"}
```

Use port 8182 for Floci (`make up PROFILE=neptune-local`) or 28182 for the plain Gremlin Server. `%%gremlin` cells work. `%status`, `%%oc` and the loader magics need Neptune's HTTPS endpoints and do not work locally.
