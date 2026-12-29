from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import boto3
import neo4j
import pytest
from botocore.exceptions import ReadTimeoutError
from botocore.stub import Stubber
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from parity_lab.backends import neptune_cypher
from parity_lab.backends.neptune_cypher import BOLT_SPEC, HTTPS_SPEC, NeptuneOpenCypherAdapter, NeptuneQueryError
from parity_lab.backends.registry import BackendContext
from parity_lab.config import Settings
from parity_lab.model import Row, Seed
from parity_lab.ports import BackendError, QueryNotAvailable
from parity_lab.questions import QUESTIONS

ENDPOINT = "https://lab.cluster-test.us-east-1.neptune.amazonaws.com:8182"


class SimulatedBoltError(Neo4jError):
    def __init__(self, code: str, message: str) -> None:
        self._test_code = code
        self._test_message = message
        super().__init__(message)

    @property
    def code(self) -> str:
        return self._test_code

    @property
    def message(self) -> str:
        return self._test_message


@pytest.fixture
def data_client() -> Iterator[tuple[Any, Stubber]]:
    client = boto3.client(
        "neptunedata",
        endpoint_url=ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="test-key",
        aws_secret_access_key="test-secret",
    )
    with Stubber(client) as stub:
        yield client, stub
        stub.assert_no_pending_responses()
    client.close()


def test_neptune_https_runs_acl_and_portable_and_rewritten_forms(
    monkeypatch: pytest.MonkeyPatch, data_client: tuple[Any, Stubber]
) -> None:
    client, stub = data_client
    monkeypatch.setattr(neptune_cypher, "data_client", lambda _: client)
    monkeypatch.setattr(
        neptune_cypher,
        "engine_status",
        lambda _: {"dbEngineVersion": "1.5.0.1", "opencypher": {"version": "Neptune-9.0.20190305-1.1"}},
    )
    adapter = HTTPS_SPEC.factory(BackendContext(Settings()))
    assert HTTPS_SPEC.compare == "all"
    assert not HTTPS_SPEC.owns_data
    assert adapter.readable_documents(()) == set()
    acl_params = json.dumps({"groups": ["analysis"]})
    stub.add_response(
        "execute_open_cypher_query",
        {"results": [{"id": "D-001"}]},
        {"openCypherQuery": neptune_cypher._ACL_QUERY, "parameters": acl_params},
    )
    assert adapter.readable_documents(["analysis"]) == {"D-001"}
    params = {"docs": ["D-001"]}
    for query, text in ((QUESTIONS["Q01"], QUESTIONS["Q01"].cypher), (QUESTIONS["Q09"], QUESTIONS["Q09"].opencypher)):
        assert adapter.supports(query)
        stub.add_response(
            "execute_open_cypher_query",
            {"results": [{"answer": "Synthetic answer", "citations": ["D-001-P1"]}]},
            {"openCypherQuery": text, "parameters": json.dumps(params)},
        )
        assert adapter.run(query, params) == [Row("Synthetic answer", ("D-001-P1",))]
    assert not adapter.supports(QUESTIONS["Q11"])
    assert not adapter.supports(QUESTIONS["Q13"])
    with pytest.raises(QueryNotAvailable):
        adapter.run(QUESTIONS["Q13"], params)
    assert adapter.server_version() == "Amazon Neptune 1.5.0.1, openCypher Neptune-9.0.20190305-1.1 over HTTPS"


def test_neptune_https_distinguishes_a_query_rejection_from_an_aws_permission_error(
    monkeypatch: pytest.MonkeyPatch, data_client: tuple[Any, Stubber]
) -> None:
    client, stub = data_client
    monkeypatch.setattr(neptune_cypher, "data_client", lambda _: client)
    adapter = HTTPS_SPEC.factory(BackendContext(Settings()))
    assert isinstance(adapter, NeptuneOpenCypherAdapter)
    params = {"docs": ["D-001"]}
    query = QUESTIONS["Q09"].cypher
    request = {"openCypherQuery": query, "parameters": json.dumps(params)}
    stub.add_client_error(
        "execute_open_cypher_query",
        service_error_code="MalformedQueryException",
        service_message="Unsupported subquery\nwithin expression",
        http_status_code=400,
        expected_params=request,
    )
    with pytest.raises(NeptuneQueryError) as rejected:
        adapter.run_probe(query, params)
    assert rejected.value.code == "MalformedQueryException"
    assert rejected.value.engine_message == "Unsupported subquery within expression"
    stub.add_client_error(
        "execute_open_cypher_query",
        service_error_code="AccessDeniedException",
        service_message="mock authorization failure",
        http_status_code=403,
        expected_params=request,
    )
    with pytest.raises(BackendError, match="AccessDeniedException") as denied:
        adapter.run_probe(query, params)
    assert not isinstance(denied.value, NeptuneQueryError)


def test_neptune_open_cypher_rejects_unexpected_result_rows() -> None:
    query = MagicMock()
    adapter = NeptuneOpenCypherAdapter(
        "neptune-opencypher",
        "HTTPS",
        "1.5.0.1",
        query,
        dict,
    )
    params = {"docs": ["D-001"]}
    query.return_value = [{"id": ""}]
    with pytest.raises(BackendError, match="invalid document IDs"):
        adapter.readable_documents(["analysis"])
    query.return_value = [{"answer": "Synthetic answer"}]
    with pytest.raises(BackendError, match="invalid answer row"):
        adapter.run(QUESTIONS["Q01"], params)
    query.return_value = [{"answer": "Synthetic answer", "citations": ["D-001-P1", None]}]
    with pytest.raises(BackendError, match="invalid citations"):
        adapter.run(QUESTIONS["Q01"], params)
    query.return_value = [{"answer": None, "citations": []}]
    assert adapter.run(QUESTIONS["Q01"], params) == []
    with pytest.raises(BackendError, match="engine and openCypher versions"):
        adapter.server_version()
    with pytest.raises(BackendError, match="Seed the shared Neptune graph"):
        adapter.load(MagicMock(spec=Seed))


def test_neptune_https_fails_on_incomplete_responses_and_network_timeouts() -> None:
    client = MagicMock()
    client.execute_open_cypher_query.return_value = {}
    with pytest.raises(BackendError, match="response without results"):
        neptune_cypher._https_query(client, "RETURN 1", {})
    client.execute_open_cypher_query.return_value = {"results": ["malformed"]}
    with pytest.raises(BackendError, match="invalid openCypher result records"):
        neptune_cypher._https_query(client, "RETURN 1", {})
    client.execute_open_cypher_query.side_effect = ReadTimeoutError(endpoint_url=ENDPOINT)
    with pytest.raises(BackendError, match="Neptune HTTPS openCypher request failed") as timeout:
        neptune_cypher._https_query(client, "RETURN 1", {})
    assert not isinstance(timeout.value, NeptuneQueryError)


def test_neptune_bolt_uses_a_read_session_and_keeps_iam_errors_separate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    driver = MagicMock()
    session = driver.session.return_value.__enter__.return_value
    session.run.return_value.data.return_value = [{"answer": "A", "citations": ["D-001-P1"]}]
    monkeypatch.setattr(neptune_cypher, "_bolt_driver", lambda _: driver)
    ctx = BackendContext(Settings())
    adapter = BOLT_SPEC.factory(ctx)
    assert BOLT_SPEC.compare == "all"
    assert not BOLT_SPEC.owns_data
    assert adapter.run(QUESTIONS["Q01"], {"docs": ["D-001"]}) == [Row("A", ("D-001-P1",))]
    driver.session.assert_called_once_with(default_access_mode=neo4j.READ_ACCESS)
    args, kwargs = session.run.call_args
    assert args[0].text == QUESTIONS["Q01"].cypher
    assert args[0].timeout == ctx.settings.query_timeout_seconds
    assert kwargs == {"parameters": {"docs": ["D-001"]}}
    session.run.side_effect = SimulatedBoltError("Neo.ClientError.Statement.SyntaxError", "parse failed")
    with pytest.raises(NeptuneQueryError):
        adapter.run(QUESTIONS["Q01"], {"docs": ["D-001"]})
    session.run.side_effect = SimulatedBoltError("Neo.ClientError.Security.Unauthorized", "IAM denied")
    with pytest.raises(BackendError, match=r"Security\.Unauthorized") as denied:
        adapter.run(QUESTIONS["Q01"], {"docs": ["D-001"]})
    assert not isinstance(denied.value, NeptuneQueryError)
    session.run.side_effect = ServiceUnavailable("connection failed")
    with pytest.raises(BackendError, match="Neptune Bolt openCypher request failed") as disconnected:
        adapter.run(QUESTIONS["Q01"], {"docs": ["D-001"]})
    assert not isinstance(disconnected.value, NeptuneQueryError)
    adapter.close()
    ctx.resources.close()
    driver.close.assert_called_once_with()


def test_neptune_bolt_signs_with_temporary_credentials_and_trusted_tls(monkeypatch: pytest.MonkeyPatch) -> None:
    session = boto3.Session(
        aws_access_key_id="test-key", aws_secret_access_key="test-secret", aws_session_token="test-session-token"
    )
    monkeypatch.setattr(neptune_cypher, "endpoint_url", lambda _: ENDPOINT)
    monkeypatch.setattr(neptune_cypher, "session_for", lambda _: session)
    factory = MagicMock()
    monkeypatch.setattr(neo4j.GraphDatabase, "driver", factory)
    neptune_cypher._bolt_driver(BackendContext(Settings()))
    args, kwargs = factory.call_args
    assert args == ("bolt+s://lab.cluster-test.us-east-1.neptune.amazonaws.com:8182",)
    assert kwargs["max_transaction_retry_time"] == 0
    auth = kwargs["auth"].get_auth()
    assert auth.scheme == "basic"
    assert auth.realm == "realm"
    signed = json.loads(auth.credentials)
    assert signed["HttpMethod"] == "GET"
    assert signed["Host"] == "lab.cluster-test.us-east-1.neptune.amazonaws.com:8182"
    assert signed["X-Amz-Security-Token"] == "test-session-token"
    assert "/us-east-1/neptune-db/aws4_request" in signed["Authorization"]
    assert "SignedHeaders=host;x-amz-date;x-amz-security-token" in signed["Authorization"]


def test_neptune_bolt_requires_aws_credentials() -> None:
    session = MagicMock(spec=boto3.Session)
    session.get_credentials.return_value = None
    with pytest.raises(BackendError, match="requires credentials from the AWS provider chain"):
        neptune_cypher._bolt_auth(session, ENDPOINT, "us-east-1")
