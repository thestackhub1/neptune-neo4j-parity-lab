"""Run the lab's openCypher on Amazon Neptune Database over HTTPS or Bolt."""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

import neo4j
from boto3 import Session
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.exceptions import BotoCoreError, ClientError
from neo4j.auth_management import AuthManagers, ExpiringAuth
from neo4j.exceptions import DriverError, Neo4jError

from parity_lab.backends.neptune import data_client, endpoint_url, engine_status, session_for
from parity_lab.backends.registry import BackendContext, BackendSpec
from parity_lab.checker import neptune_text
from parity_lab.model import Row, Seed
from parity_lab.ports import BackendError, QueryNotAvailable
from parity_lab.questions import Question

_ACL_QUERY = "MATCH (g:Group)-[:CAN_READ]->(d:Document) WHERE g.name IN $groups RETURN DISTINCT d.id AS id"
_HTTPS_QUERY_ERRORS = frozenset({"MalformedQueryException", "ParsingException", "UnsupportedOperationException"})
_BOLT_QUERY_ERRORS = _HTTPS_QUERY_ERRORS | frozenset(
    {
        "Neo.ClientError.Statement.SyntaxError",
        "Neo.ClientError.Statement.SemanticError",
        "Neo.ClientError.Statement.UnsupportedOperation",
    }
)
Records = list[dict[str, Any]]
ReadQuery = Callable[[str, Mapping[str, Any]], Records]


class NeptuneQueryError(BackendError):
    """A query was rejected by the engine, rather than failing at connection or authorization."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.engine_message = " ".join(message.split())[:500]
        super().__init__(f"Neptune openCypher rejected the query ({code})")


class NeptuneOpenCypherAdapter:
    def __init__(
        self,
        name: str,
        transport: str,
        target_engine: str,
        query: ReadQuery,
        engine_status: Callable[[], dict[str, Any]],
    ) -> None:
        self.name = name
        self._transport = transport
        self._target_engine = target_engine
        self._query = query
        self._engine_status = engine_status

    def supports(self, question: Question) -> bool:
        return neptune_text(question, self._target_engine) is not None

    def load(self, seed: Seed) -> None:
        raise BackendError("Seed the shared Neptune graph with the Neptune Gremlin backend.")

    def readable_documents(self, groups: Sequence[str]) -> set[str]:
        if not groups:
            return set()
        records = self._query(_ACL_QUERY, {"groups": list(groups)})
        if any(not isinstance(record.get("id"), str) or not record["id"] for record in records):
            raise BackendError(f"{self.name} returned invalid document IDs")
        return {record["id"] for record in records}

    def run(self, question: Question, params: Mapping[str, Any]) -> list[Row]:
        text = neptune_text(question, self._target_engine)
        if text is None:
            raise QueryNotAvailable(f"{question.id} has no form for {self.name}")
        rows: list[Row] = []
        for record in self._query(text, params):
            if "answer" not in record or "citations" not in record:
                raise BackendError(f"{self.name} returned an invalid answer row")
            answer, citations = record["answer"], record["citations"]
            if answer is None:
                continue
            if not isinstance(citations, list) or any(not isinstance(c, str) or not c for c in citations):
                raise BackendError(f"{self.name} returned invalid citations")
            rows.append(Row(str(answer), tuple(citations)))
        return rows

    def run_probe(self, text: str, params: Mapping[str, Any]) -> Records:
        """Run a fixed probe from the phase-two suite with the caller's read-only IAM role."""
        return self._query(text, params)

    def server_version(self) -> str:
        status = self._engine_status()
        engine = status.get("dbEngineVersion")
        cypher = status.get("opencypher")
        version = cypher.get("version") if isinstance(cypher, dict) else None
        if not isinstance(engine, str) or not engine or not isinstance(version, str) or not version:
            raise BackendError("Neptune engine status did not include its engine and openCypher versions")
        return f"Amazon Neptune {engine}, openCypher {version} over {self._transport}"

    def close(self) -> None:
        # The clients are shared and closed by the composition root.
        pass


def _https_query(client: Any, text: str, params: Mapping[str, Any]) -> Records:
    try:
        records = client.execute_open_cypher_query(
            openCypherQuery=text,
            parameters=json.dumps(dict(params), allow_nan=False),
        )["results"]
    except ClientError as exc:
        error = exc.response["Error"]
        code = error["Code"]
        if code in _HTTPS_QUERY_ERRORS:
            detail = exc.response.get("detailedMessage") or error.get("Message", "")
            raise NeptuneQueryError(code, str(detail)) from exc
        raise BackendError(f"Neptune HTTPS openCypher request failed ({code})") from exc
    except BotoCoreError as exc:
        raise BackendError("Neptune HTTPS openCypher request failed") from exc
    except KeyError as exc:
        raise BackendError("Neptune returned an openCypher response without results") from exc
    if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
        raise BackendError("Neptune returned invalid openCypher result records")
    return records


def _bolt_auth(session: Session, endpoint: str, region: str) -> neo4j.Auth:
    credentials = session.get_credentials()
    if credentials is None:
        raise BackendError("Neptune Bolt requires credentials from the AWS provider chain")
    # Neptune accepts a signed GET on /opencypher inside the Bolt authentication token.
    request = AWSRequest(method="GET", url=f"{endpoint}/opencypher", headers={"Host": urlsplit(endpoint).netloc})
    SigV4Auth(credentials.get_frozen_credentials(), "neptune-db", region).add_auth(request)
    fields = ("Authorization", "X-Amz-Date", "X-Amz-Security-Token", "Host")
    signed: dict[str, str] = {field: request.headers[field] for field in fields if field in request.headers}
    signed["HttpMethod"] = "GET"
    return neo4j.basic_auth("username", json.dumps(signed), realm="realm")


def _bolt_driver(ctx: BackendContext) -> neo4j.Driver:
    settings = ctx.settings
    endpoint = endpoint_url(settings)
    session = session_for(ctx)

    def auth() -> ExpiringAuth:
        # SigV4 authentication is short-lived. Refresh before the five-minute window closes.
        return ExpiringAuth(_bolt_auth(session, endpoint, settings.neptune_region)).expires_in(240)

    return neo4j.GraphDatabase.driver(
        f"bolt+s://{urlsplit(endpoint).netloc}",
        auth=AuthManagers.bearer(auth),
        connection_timeout=settings.connect_timeout_seconds,
        connection_acquisition_timeout=settings.connect_timeout_seconds * 2,
        max_transaction_retry_time=0,
    )


def _bolt_query(driver: neo4j.Driver, timeout: float, text: str, params: Mapping[str, Any]) -> Records:
    try:
        with driver.session(default_access_mode=neo4j.READ_ACCESS) as session:
            return session.run(neo4j.Query(text, timeout=timeout), parameters=dict(params)).data()
    except Neo4jError as exc:
        code = exc.code
        if code in _BOLT_QUERY_ERRORS:
            raise NeptuneQueryError(code, exc.message) from exc
        raise BackendError(f"Neptune Bolt openCypher request failed ({code})") from exc
    except (DriverError, BotoCoreError) as exc:
        raise BackendError("Neptune Bolt openCypher request failed") from exc


def _https(ctx: BackendContext) -> NeptuneOpenCypherAdapter:
    client = data_client(ctx)
    return NeptuneOpenCypherAdapter(
        "neptune-opencypher",
        "HTTPS",
        ctx.settings.target_engine,
        lambda text, params: _https_query(client, text, params),
        lambda: engine_status(ctx),
    )


def _bolt(ctx: BackendContext) -> NeptuneOpenCypherAdapter:
    driver = ctx.resources.get("neptune-bolt-driver", lambda: _bolt_driver(ctx), lambda item: item.close())
    return NeptuneOpenCypherAdapter(
        "neptune-bolt",
        "Bolt",
        ctx.settings.target_engine,
        lambda text, params: _bolt_query(driver, ctx.settings.query_timeout_seconds, text, params),
        lambda: engine_status(ctx),
    )


HTTPS_SPEC = BackendSpec(
    name="neptune-opencypher",
    factory=_https,
    description="Amazon Neptune Database openCypher over HTTPS with IAM authentication",
    owns_data=False,
)
BOLT_SPEC = BackendSpec(
    name="neptune-bolt",
    factory=_bolt,
    description="Amazon Neptune Database openCypher over Bolt with IAM authentication",
    owns_data=False,
)
