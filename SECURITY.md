# Security policy

## Scope

Both the local lab and the optional live Neptune comparison use synthetic data. It is not meant to run in production. Even so, reports about the access control logic, token checks, secret handling, the audit log or the supply chain are welcome.

## Supported versions

Only the latest release and `main` get fixes.

## Reporting a problem

Please do not open a public issue for a security problem. Use GitHub's [private vulnerability reporting](https://github.com/thestackhub1/neptune-neo4j-parity-lab/security/advisories/new) on this repository (Security tab, "Report a vulnerability"). I aim to acknowledge reports within 5 working days and to agree on a fix and disclosure date with you.

## Practices in this repo

- **Secrets.** None are committed. `make env` generates local passwords into a gitignored `.env` (mode 600). gitleaks runs as a pre-commit hook, and `make secrets-scan` scans the full history. Logs redact token and password fields, `parity config` masks secrets, and settings errors never echo values.
- **Access.** Deny by default. Tokens are verified with RS256 against the realm's JWKS, with issuer, audience and expiry checks. Every hop of every product query is filtered to the caller's readable documents, and any row citing another document is dropped. See the [threat model](docs/threat-model.md).
- **Supply chain.** Python dependencies are locked (`uv.lock`) and audited with pip-audit (`make audit-deps`). Maintainers update the upstream image digests manually. Every runtime image must pass the fixable HIGH and CRITICAL check, including the server launched by Floci. CycloneDX SBOMs (`make sbom`) and Trivy image scans (`make scan-images`) run locally. Current scan results: [docs/security/scan-findings.md](docs/security/scan-findings.md).
- **Containers.** Compose publishes ports on 127.0.0.1 and sets `no-new-privileges`. Services drop all capabilities by default. The optional Floci entrypoint adds back `SETUID`, `SETGID`, `CHOWN` and `SYS_CHROOT` to switch users. Floci also needs the Docker socket. Use it only on a trusted development host. The API runs as a non-root user with a read-only root file system.
