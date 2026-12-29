"""Read-only validation of a seeded, IAM-enabled Neptune Database cluster."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import aiohttp

from parity_lab.auth import Principal
from parity_lab.backends.neptune import endpoint_url, engine_status
from parity_lab.backends.neptune_cypher import NeptuneOpenCypherAdapter, NeptuneQueryError
from parity_lab.backends.registry import BackendContext
from parity_lab.bootstrap import Container
from parity_lab.model import load_seed
from parity_lab.parity import run_parity
from parity_lab.pivot import run_pivot_probe
from parity_lab.ports import BackendError
from parity_lab.questions import QUESTIONS
from parity_lab.report import FileReportSink

PHASE2_BACKENDS = ("neo4j", "neptune-gremlin", "neptune-opencypher", "neptune-bolt")
LIVE_BACKENDS = PHASE2_BACKENDS[1:]
PROBES = {
    "q09-original": QUESTIONS["Q09"].cypher,
    "exists-subquery": "WITH 1 AS x RETURN EXISTS { MATCH (n:Entity) WHERE n.name IS NOT NULL } AS value",
    "count-subquery": "RETURN COUNT { MATCH (n:Entity) WHERE n.name IS NOT NULL RETURN n } AS value",
    "collect-subquery": "RETURN COLLECT { MATCH (n:Entity) WHERE n.name IS NOT NULL RETURN n.name } AS value",
    "union-in-call": (
        "WITH $docs AS docs CALL { "
        "WITH docs MATCH (v:Entity)-[s:SUPPLIES]->() WHERE s.doc IN docs RETURN v.name AS answer, s.passage AS cite "
        "UNION WITH docs MATCH ()-[s:SUPPLIES]->(p:Entity) WHERE s.doc IN docs "
        "RETURN p.name AS answer, s.passage AS cite "
        "} RETURN answer, collect(cite) AS citations"
    ),
}


def _expected_questions(backend: str) -> set[str]:
    if backend == "neptune-gremlin":
        return set(QUESTIONS) - {"Q13"}
    return {question.id for question in QUESTIONS.values() if question.expected != "blocked"}


def parity_issues(report: Mapping[str, Any], user_count: int) -> list[str]:
    issues = []
    for backend in LIVE_BACKENDS:
        expected = _expected_questions(backend)
        covered = {question["id"] for question in report["questions"] if backend in question["compared_backends"]}
        tally = report["summary"]["by_backend"].get(backend, {})
        if covered != expected or tally.get("compared") != len(expected) * user_count:
            issues.append(f"{backend}: incomplete or unexpected question coverage")
        if tally.get("matched") != len(expected) * user_count:
            issues.append(f"{backend}: some cases differed from Neo4j or did not run")
    return issues


def _language_probes(adapter: NeptuneOpenCypherAdapter, docs: list[str]) -> dict[str, Any]:
    outcomes: dict[str, Any] = {}
    for name, query in PROBES.items():
        try:
            params = {"docs": docs} if "$docs" in query else {}
            rows = adapter.run_probe(query, params)
        except NeptuneQueryError as exc:
            outcomes[name] = {"status": "rejected", "code": exc.code, "message": exc.engine_message}
        except BackendError as exc:
            outcomes[name] = {"status": "error", "message": str(exc)}
        else:
            outcomes[name] = {"status": "accepted", "rows": len(rows)}
    return outcomes


async def _unsigned_gremlin(origin: str, timeout: float) -> dict[str, Any]:
    url = "wss://" + origin.removeprefix("https://") + "/gremlin"
    try:
        async with (
            aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout), trust_env=False) as session,
            session.ws_connect(url),
        ):
            return {"refused": False, "reason": "WebSocket handshake succeeded without IAM credentials"}
    except aiohttp.WSServerHandshakeError as exc:
        return {"refused": exc.status in (401, 403), "http_status": exc.status}
    except (aiohttp.ClientError, TimeoutError) as exc:
        return {"refused": False, "reason": type(exc).__name__}


def _pivot_evidence(container: Container, principals: Mapping[str, Principal]) -> dict[str, Any]:
    evidence: dict[str, Any] = {}
    for name in LIVE_BACKENDS:
        try:
            result = run_pivot_probe({name: container.backends[name]}, principals)
        except BackendError as exc:
            evidence[name] = {"passed": False, "error": str(exc)}
            continue
        summary = result["summary"]
        evidence[name] = {
            "passed": summary["checks"] == len(principals)
            and summary["raw_rows_citing_denied"] > 0
            and summary["denied_citations_after_filter"] == 0,
            **result,
        }
    return evidence


def _verify_engine(status: Mapping[str, Any], target: str) -> None:
    deployed = str(status.get("dbEngineVersion", "")).split(".R", 1)[0]
    if deployed != target:
        raise BackendError(f"Neptune engine version does not match the parity target {target}")
    if status.get("status") != "healthy" or status.get("role") != "writer":
        raise BackendError("use the healthy Neptune writer endpoint")
    if status.get("features", {}).get("IAMAuthentication") != "enabled":
        raise BackendError("this Phase 2 cluster must enforce IAM authentication")


def collect_evidence(
    container: Container, principals: Mapping[str, Principal]
) -> tuple[dict[str, Any], dict[str, Any]]:
    settings = container.settings
    ctx = BackendContext(settings, container.resources)
    status = engine_status(ctx)
    _verify_engine(status, settings.target_engine)
    report = run_parity(
        container.service,
        principals,
        QUESTIONS,
        settings.target_engine,
        "keycloak",
        scopes=container.scopes,
        live_neptune=True,
    )
    adapter = container.backends["neptune-opencypher"]
    if not isinstance(adapter, NeptuneOpenCypherAdapter):
        raise BackendError("Phase 2 requires the real Neptune openCypher adapter")
    docs = [document.id for document in load_seed(settings.seed_dir).documents]
    probes = _language_probes(adapter, docs)
    unsigned = asyncio.run(_unsigned_gremlin(endpoint_url(settings), settings.connect_timeout_seconds))
    pivot = _pivot_evidence(container, principals)
    issues = parity_issues(report, len(principals))
    if not unsigned["refused"]:
        issues.append("unsigned Gremlin WebSocket refusal was not confirmed")
    issues.extend(
        f"{name}: query acceptance was not established" for name, value in probes.items() if value["status"] == "error"
    )
    issues.extend(f"{name}: pivot probe did not pass" for name, value in pivot.items() if not value["passed"])
    return report, {"engine": status, "unsigned_gremlin": unsigned, "probes": probes, "pivot": pivot, "issues": issues}


def write_evidence(directory: Path, report: Mapping[str, Any], evidence: Mapping[str, Any]) -> tuple[Path, ...]:
    paths = FileReportSink(directory, "parity-report-neptune").write(report)
    evidence_file = directory / "phase2-evidence.json"
    evidence_file.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return (*paths, evidence_file)
