# Phase 2. Validate against Amazon Neptune Database

Run this check from an existing runner that can reach a private Neptune writer. The input data is the lab's synthetic seed. The Neo4j reference and Keycloak run in Docker on the same runner. Terraform and cloud data access use the intended AWS account and temporary credentials.

## Live run on 2026-12-29

All **343 comparisons** matched Neo4j 2026.10.2, including 96 refusals. The [results](results.md#live-amazon-neptune-database) explain the matrix and the query forms the parser rejected. See the [report](../results/parity-report-neptune.md), [case data](../results/parity-report-neptune.json) and [engine evidence](../results/phase2-evidence.json).

- **Workload.** We ran [commit 60459f7](https://github.com/thestackhub1/neptune-neo4j-parity-lab/commit/60459f7fceb8f6d285c439c37d3c5f303078d5df) with Python 3.12.16, seven Keycloak users and a synthetic graph. The validation command took 36.923 seconds, including the checks around the queries. The report records individual application timings.
- **Writer.** One private, encrypted Neptune Standard `db.t4g.medium` in `us-east-1` reported `1.5.0.1.R1`, `tinkerpop-3.8.1` and openCypher `Neptune-9.0.20190305-1.0`. The [AWS release notes](https://docs.aws.amazon.com/neptune/latest/userguide/engine-releases-1.5.0.1.html) list `Neptune-9.0.20190305-1.1` for openCypher. The report records the writer's own status response.
- **Runner.** A temporary `t3.large` with a 30 GB gp3 volume ran Neo4j and Keycloak in Docker. During cold start, we raised the Neo4j container memory limit from 1,280 MiB to 2 GiB after an out-of-memory restart and enabled Unlimited CPU credits on the runner. Allow for surplus credits when estimating cost.
- **Access.** The initial Gremlin seed received HTTP 403. We verified that the graph was still empty, applied the [seed policy](../infra/terraform/README.md) to the disposable cluster and allowed IAM to propagate. We removed both mutation permissions before running the comparisons. The application audit chain verified all 469 entries.
- **Time and cleanup.** Setup started at 07:43:10 UTC. Terraform finished at 08:14:13 UTC, after 31 minutes and 3 seconds. Both Terraform states were empty. AWS confirmed that the writer, cluster, snapshots, runner volume, temporary network and runner IAM resources were gone and the runner had terminated.
- **Estimated cost.** Prorating compute, IPv4 and storage over the full window gives about $0.096. CloudWatch showed 86,470 volume I/Os at the time of the check, about $0.017. Allowing roughly $0.005 for the observed surplus credit balance gives about **$0.12** before transfer and tax. Metrics can arrive late. The final billed amount was unavailable at teardown.

## Cost and preflight

One Neptune Standard `db.t4g.medium` writer in N. Virginia costs $0.093 per hour. For four hours, compute is $0.372 and an initial 10 GB of storage adds about $0.006 using a 730-hour month. I/O is $0.20 per million requests. These figures exclude runner costs, surplus CPU credits, transfer, and tax. Budget for provisioning and teardown, and use the AWS bill for the actual cost of the session. [Neptune rate card](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonNeptune/current/us-east-1/index.json) · [Storage allocation](https://docs.aws.amazon.com/neptune/latest/userguide/storage.html)

Use the [Terraform instructions](../infra/terraform/README.md) to verify account identity, orderability in the intended Region, and the reviewed plan before provisioning. Run the test against the Terraform writer hostname. That hostname is used for TLS certificate verification and SigV4 signing. [Neptune TLS](https://docs.aws.amazon.com/neptune/latest/userguide/security-ssl.html)

## Seed the disposable cluster

Run these commands from the repository root on the VPC runner. Set the writer host, port, Region and engine from the reviewed Terraform deployment. The example uses the default Region, port and engine.

```sh
uv sync --locked
make up
make seed

export PARITY_NEPTUNE_REGION=us-east-1
export PARITY_TARGET_ENGINE=1.5.0.1
export PARITY_NEPTUNE_ENDPOINT="https://$(terraform -chdir=infra/terraform output -raw endpoint):8182"
export PARITY_RESULTS_DIR=var/phase2
export PARITY_AUDIT_PATH=var/phase2/audit.jsonl

PARITY_BASELINE_BACKEND=neptune-gremlin PARITY_NEPTUNE_SEED_EMPTY=true \
  uv run --locked parity --backends neptune-gremlin seed
```

When Terraform runs on a different machine, set `PARITY_NEPTUNE_ENDPOINT` on the runner using the Terraform output. The loader requires an explicitly enabled seed operation and an empty graph. If seeding fails, confirm that the graph is empty before retrying. Replace the disposable cluster if any vertices were written or you cannot verify the count. Give the runner the [cluster-scoped seed permissions](../infra/terraform/README.md) only for loading. Remove both `WriteDataViaQuery` and `DeleteDataViaQuery` before validation. Keep only `ReadDataViaQuery` and `GetEngineStatus` for the comparison. The local Docker baseline must be seeded separately with `make seed`. [Neptune IAM data actions](https://docs.aws.amazon.com/neptune/latest/userguide/iam-dp-actions.html)

## Run and read the report

```sh
uv run --locked parity phase2
uv run --locked parity audit-verify
```

- `var/phase2/parity-report-neptune.json` and `.md` compare Gremlin over secure WebSocket and openCypher over HTTPS and Bolt with the same Neo4j reference. The matrix requires 119 Gremlin comparisons and 112 on each openCypher transport for the seven demo users. Query errors and missing comparisons fail the run. The report includes p50 and p95 application time for each question and transport.
- `var/phase2/phase2-evidence.json` records the engine and protocol versions, the unsigned WebSocket refusal, and the retrieval pivot for each live adapter. The pivot must find a denied citation in the deliberately unfiltered synthetic query and return zero denied citations after authorization.
- The evidence file records the live parser's response to the original Q09, independent `EXISTS`, `COUNT` and `COLLECT` probes, and the scope-free `CALL { ... UNION ... }` form for Q10. A syntax or compatibility rejection is useful evidence. An IAM, connection, or service error leaves the probe unresolved.

Record the date, the run duration and the billed cost when available. Preserve the report and evidence separately from the original reports in `results/`. Use the [teardown checklist](../infra/terraform/README.md#teardown) even when validation fails.

AWS lists September 16, 2026 as the lifecycle release date for 1.4.7.1, and September 18 as the deployment date in the version-specific note. The status output should record the engine used on the writer for this run. [AWS engine lifecycle table](https://docs.aws.amazon.com/neptune/latest/userguide/engine-releases.html) · [AWS 1.4.7.1 release note](https://docs.aws.amazon.com/neptune/latest/userguide/engine-releases-1.4.7.1.html)
