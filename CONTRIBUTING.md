# Contributing

Thanks for taking the time to help. Please read the [Code of Conduct](CODE_OF_CONDUCT.md) first.

## Setup

```bash
uv sync --locked
uvx pre-commit install   # ruff, whitespace, YAML, gitleaks, actionlint and mypy before each commit
make unit                # no Docker needed; enforces the unit coverage gate
make check               # classify the 18 queries without starting Docker
```

Day to day you can also run the steps one by one: `make up`, `make seed`, `make test`, `make report`, `make pivot`, `make audit-verify`, `make down`. See `make help` and the [runbook](docs/runbook.md).

## Quality gates

Run the [local checks](README.md#local-checks) before opening a pull request. GitHub Actions is disabled. Both `make e2e` commands reset the lab volumes first.

- `make lint`: ruff (lint and format) and strict mypy.
- `make unit`: unit and offline contract tests, coverage at least 78 percent.
- `make e2e` and `make e2e PROFILE=neptune-local`: the full suite with coverage at least 88 percent, the parity report, the pivot probe, the audit chain check and an API smoke test.
- `make audit-deps`, `make secrets-scan` and `make sbom` for the locked dependencies, Git history and CycloneDX inventory.
- `make scan-images` for all five Compose runtime images. Any fixable HIGH or CRITICAL finding fails the check. Run the [container API smoke test](README.md#http-api) as well.
- `make pre-commit` across all tracked files. The workflow linter skips when there are no workflow files.

Review the [generated reports](docs/runbook.md#read-the-reports) before staging changes. For infrastructure changes, run the [mocked Terraform checks](infra/terraform/README.md#validate-locally).

## Guidelines

- Keep pull requests small and focused. Add or update tests with each change.
- New Neptune checker rules need a link to the AWS page that documents the limit.
- New questions must take `$docs` and filter every hop, and should get a Gremlin form in `src/parity_lab/backends/gremlin_forms.py` or a clear reason why there is none.
- New backends: add a module under `src/parity_lab/backends/` that exposes a `BackendSpec`, add one line to `[project.entry-points."parity_lab.backends"]` in `pyproject.toml`, and make it pass the contract suite in `tests/contract/` (subclass `BackendContract`). Do not edit the service, parity runner, CLI or API for a new backend.
- Pin every external image by digest. Include new runtimes in the Compose image check.
- Never commit secrets, real company data or personal data. The seed data is made up on purpose.
- Record decisions that change the design as a new ADR in `docs/adr`, and add a line to `CHANGELOG.md` under "Unreleased".

## Releases

Versions follow [Semantic Versioning](https://semver.org/). To release: move the "Unreleased" entries in `CHANGELOG.md` under a new version heading, bump `version` in `pyproject.toml`, merge, then tag `vX.Y.Z` on `main` and publish a GitHub release with the changelog section as notes.

## Commit messages

Use short, plain messages in the imperative mood, such as "Add rule for MANDATORY MATCH".
