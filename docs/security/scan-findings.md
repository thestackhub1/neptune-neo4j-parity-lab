# Container and dependency checks

On 2026-12-29, the four third-party runtimes went from 348 HIGH and 5 CRITICAL package findings to zero at the lab's threshold. The API image also passed. These counts include repeated advisories across packages. They cover fixes available for Linux amd64 at scan time, so lower severities and issues without a published fix are outside this result.

## Runtime images

We compared the upstream pins at `92269af` with the images used by both Compose profiles. Trivy 0.77.0 used its 2026-12-29 07:14 UTC database and the same `--scanners vuln --ignore-unfixed --severity HIGH,CRITICAL` settings on both sides.

| Runtime | Before HIGH | Before CRITICAL | After HIGH | After CRITICAL |
| --- | ---: | ---: | ---: | ---: |
| Neo4j 2026.10.2 | 226 | 1 | 0 | 0 |
| Gremlin Server 3.8.1 | 108 | 4 | 0 | 0 |
| Keycloak 26.8.3 to 26.8.4 | 11 | 0 | 0 | 0 |
| Floci 2.7.0 | 3 | 0 | 0 | 0 |

The Gremlin row counts the original standalone server once. Floci used to start a separate Alpine-patched build that still carried the same 42 Java findings. Both paths now use the same image and string ID configuration.

- **Neo4j** keeps the comparison engine, updates Debian packages and replaces parquet-jackson 1.18.1 with 1.18.2. That archive contains its own copy of Jackson.
- **Gremlin** stays on the [Neptune-compatible release](../adr/0003-gremlin-server-as-local-stand-in.md). The build updates Alpine, BeanUtils to 1.11.0 and all 35 Netty artifacts to 4.1.142.Final. It rebuilds gremlin-shaded from the bundled Apache Maven recipe with Jackson 2.18.13 and Shade 3.6.2, retaining the relocated classes, licenses and notices.
- **Keycloak** uses the official 26.8.4 digest.
- **Floci** runs the original 2.7.0 native application, health check and privilege-dropping entry point on a refreshed Red Hat UBI 9 Micro base. Only the optional local emulator uses the Docker socket.

## Verification

- Both the standalone server and the container started by Floci ran the same Gremlin image ID. The default profile matched 161 of 161 comparisons. The local Neptune profile matched 280 of 280.
- pip-audit 2.10.1 found no known vulnerabilities in the locked Python dependencies. Gitleaks 8.30.1 reported no leaks in Git history or the staged and unstaged changes. Syft produced a CycloneDX SBOM.

## Maintenance

The image check builds all profiles, resolves their runtime images through Compose and fails on a scanner error or any fixable HIGH or CRITICAL finding. No exceptions were added. Prefer upstream releases when they contain these fixes. When updating Netty, preserve the native classifiers and refresh the Maven Central checksums in `deploy/floci/jars.sha256`. Run both end-to-end profiles after changing the jars. Rebuild without the Docker layer cache when refreshing distribution packages.

## Historical code scanning (first run on main)

These results predate the removal of the hosted CodeQL, Scorecard and dependency review workflows.

- **CodeQL `py/log-injection` (medium), `api.py`.** The 503 log line included the backend name from the request body. Only known backend names reach that line, but the code now logs `unknown` for anything that is not a registered backend, so no caller text reaches the logs. Fixed after v0.1.0.
- **CodeQL `py/side-effect-in-assert`, one unit test.** The call under test now runs before the `assert`. Fixed after v0.1.0.
- **CodeQL `py/ineffectual-statement` (note, 9).** These are the `...` bodies of `typing.Protocol` methods in `ports.py`, `auth.py` and `api.py`, which is the standard way to declare a protocol. Dismissed as false positives.
- **Scorecard.** Open checks are about repository settings and age, not code: required approving reviews (left off on purpose for a one-maintainer repository; branch protection is otherwise in place, see [best-practices-audit.md](../best-practices-audit.md)), "Maintained" (the repository is younger than 90 days), the OpenSSF Best Practices badge, fuzzing (not planned for a lab), and SAST coverage of older commits.
- **Dependency review** needs the repository's dependency graph, which was turned on (with Dependabot alerts) for this release.

## How to reproduce

```bash
make env
docker compose --profile '*' build --no-cache
make scan-images
make audit-deps
make secrets-scan
make sbom
```
