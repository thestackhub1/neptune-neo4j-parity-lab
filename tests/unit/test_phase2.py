from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import T

from parity_lab.backends.neptune import NeptuneGremlin, endpoint_url
from parity_lab.backends.registry import BackendContext
from parity_lab.config import Settings
from parity_lab.phase2 import LIVE_BACKENDS, _expected_questions, _verify_engine, parity_issues
from parity_lab.ports import BackendError
from parity_lab.questions import QUESTIONS

WRITER = "https://parity-phase2.cluster-abcdef.us-east-1.neptune.amazonaws.com"


def test_endpoint_requires_real_neptune_hostname_and_tls() -> None:
    settings = Settings(neptune_endpoint=WRITER)
    assert endpoint_url(settings) == WRITER + ":8182"
    for endpoint in (
        None,
        WRITER.replace("https", "http"),
        WRITER + "/status",
        WRITER + "?x=1",
        WRITER.replace("us-east-1", "us-west-2"),
        WRITER.replace("://", "://user@"),
        WRITER + ".example.org",
    ):
        with pytest.raises(BackendError):
            endpoint_url(Settings(neptune_endpoint=endpoint))


class ExistingGraph:
    def V(self) -> ExistingGraph:
        return self

    def limit(self, size: int) -> ExistingGraph:
        assert size == 1
        return self

    def has_next(self) -> bool:
        return True


def test_live_seed_keeps_native_and_logical_ids_and_refuses_existing_graph() -> None:
    graph = NeptuneGremlin(BackendContext(Settings(neptune_endpoint=WRITER)))
    with pytest.raises(BackendError, match="SEED_EMPTY"):
        graph.load(None)  # type: ignore[arg-type]
    with pytest.raises(BackendError, match="not empty"):
        graph._prepare_seed(ExistingGraph())
    vertex = graph._seed_id(__.add_v("Document"), "D-001")
    assert vertex.bytecode.step_instructions == [
        ["addV", "Document"],
        ["property", T.id, "D-001"],
        ["property", "id", "D-001"],
    ]


def test_engine_status_must_match_iam_writer() -> None:
    status = {
        "status": "healthy",
        "role": "writer",
        "dbEngineVersion": "1.5.0.1.R1",
        "features": {"IAMAuthentication": "enabled"},
    }
    _verify_engine(status, "1.5.0.1")
    for field, value in (
        ("role", "reader"),
        ("status", "recovery"),
        ("dbEngineVersion", "1.5.0.2"),
        ("features", {"IAMAuthentication": "disabled"}),
    ):
        with pytest.raises(BackendError):
            _verify_engine(status | {field: value}, "1.5.0.1")


def _result(backends_by_question: Mapping[str, Sequence[str]]) -> dict[str, Any]:
    return {
        "questions": [
            {"id": question, "compared_backends": backends} for question, backends in backends_by_question.items()
        ],
        "summary": {
            "by_backend": {
                name: {
                    "compared": sum(name in names for names in backends_by_question.values()) * 7,
                    "matched": sum(name in names for names in backends_by_question.values()) * 7,
                }
                for name in LIVE_BACKENDS
            }
        },
    }


def test_phase2_does_not_pass_when_a_transport_omits_an_expected_question() -> None:
    matrix = {
        question: [name for name in LIVE_BACKENDS if question in _expected_questions(name)] for question in QUESTIONS
    }
    report = _result(matrix)
    assert sum(tally["compared"] for tally in report["summary"]["by_backend"].values()) == 343
    assert parity_issues(report, 7) == []
    matrix["Q01"].remove("neptune-bolt")
    assert any("neptune-bolt" in issue for issue in parity_issues(_result(matrix), 7))


def test_phase2_writes_evidence_and_reports_failed_queries(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from parity_lab import phase2
    from parity_lab.auth import Principal
    from parity_lab.backends.neptune_cypher import NeptuneOpenCypherAdapter, NeptuneQueryError
    from parity_lab.backends.registry import BackendRegistry, BackendSpec
    from parity_lab.bootstrap import build_container
    from parity_lab.model import Row
    from parity_lab.pivot import PIVOT_PROBE
    from tests.conftest import FakeAdapter

    options = Settings(neptune_endpoint=WRITER, audit_path=tmp_path / "audit.jsonl")
    visible = Row("A", ("D-001-P1",))
    denied = Row("B", ("D-002-P1",))

    class Graph(FakeAdapter):
        def supports(self, question: Any) -> bool:
            return self.name != "neptune-gremlin" or question.id != "Q13"

        def run(self, question: Any, params: Mapping[str, Any]) -> list[Row]:
            if question.id == PIVOT_PROBE.id:
                return [visible, denied]
            return [visible]

    status = {
        "status": "healthy",
        "role": "writer",
        "dbEngineVersion": "1.5.0.1",
        "features": {"IAMAuthentication": "enabled"},
        "opencypher": {"version": "mock"},
    }

    def query(text: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
        if "groups" in params:
            return [{"id": "D-001"}]
        if text == phase2.PROBES["exists-subquery"]:
            raise NeptuneQueryError("MalformedQueryException", "unsupported EXISTS")
        if text == phase2.PROBES["count-subquery"]:
            raise BackendError("diagnostic request timed out")
        if text == QUESTIONS["Q01"].cypher:
            raise BackendError("question request timed out")
        rows = [visible, denied] if text == PIVOT_PROBE.cypher else [visible]
        return [{"answer": row.answer, "citations": list(row.citations)} for row in rows]

    async def unsigned(origin: str, timeout: float) -> dict[str, Any]:
        assert origin == WRITER + ":8182" and timeout > 0
        return {"refused": True, "http_status": 403}

    monkeypatch.setattr(phase2, "engine_status", lambda _: status)
    monkeypatch.setattr(phase2, "_unsigned_gremlin", unsigned)
    registry = BackendRegistry(
        [
            BackendSpec("neo4j", lambda _: Graph("neo4j", {"procurement": {"D-001"}}, []), ""),
            BackendSpec("neptune-gremlin", lambda _: Graph("neptune-gremlin", {"procurement": {"D-001"}}, []), ""),
            BackendSpec(
                "neptune-opencypher",
                lambda _: NeptuneOpenCypherAdapter("neptune-opencypher", "HTTPS", "1.5.0.1", query, lambda: status),
                "",
            ),
            BackendSpec(
                "neptune-bolt",
                lambda _: NeptuneOpenCypherAdapter("neptune-bolt", "Bolt", "1.5.0.1", query, lambda: status),
                "",
            ),
        ]
    )
    container = build_container(options, registry=registry, backend_names=list(phase2.PHASE2_BACKENDS))
    try:
        report, evidence = phase2.collect_evidence(
            container, {"alice": Principal("a", "alice", ("procurement",)), "gina": Principal("g", "gina", ())}
        )
    finally:
        container.close()
    assert report["summary"]["cases_compared"] == 98
    assert report["summary"]["cases_differed"] == 2
    assert report["differences"][0]["other"]["status"] == "error"
    assert report["questions"][0]["latency"]["neptune-gremlin"]["samples"] == 2
    assert evidence["probes"]["exists-subquery"]["status"] == "rejected"
    assert evidence["probes"]["count-subquery"]["status"] == "error"
    assert evidence["probes"]["collect-subquery"]["status"] == "accepted"
    assert all(item["passed"] for item in evidence["pivot"].values())
    assert len(evidence["issues"]) == 3
    report_json, report_markdown, evidence_json = phase2.write_evidence(tmp_path, report, evidence)
    assert "Application timing by question" in report_markdown.read_text()
    assert report_json.is_file() and evidence_json.is_file()
