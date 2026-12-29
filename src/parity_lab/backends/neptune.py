"""Real Neptune Database over TLS, using the standard AWS credential chain."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from parity_lab.backends.gremlin import GremlinAdapter
from parity_lab.backends.registry import BackendContext, BackendSpec
from parity_lab.backends.sigv4 import SigV4HandshakeSigner
from parity_lab.config import Settings
from parity_lab.model import Seed
from parity_lab.ports import BackendError


def endpoint_url(settings: Settings) -> str:
    """Require the real AWS hostname for signing and certificate verification."""
    if not settings.neptune_endpoint:
        raise BackendError("set PARITY_NEPTUNE_ENDPOINT to the HTTPS Neptune cluster endpoint")
    try:
        parts = urlsplit(settings.neptune_endpoint)
        port = parts.port if parts.port is not None else 8182
    except ValueError as exc:
        raise BackendError("PARITY_NEPTUNE_ENDPOINT is invalid") from exc
    suffix = "amazonaws.com.cn" if settings.neptune_region.startswith("cn-") else "amazonaws.com"
    domain = f"{settings.neptune_region}.neptune.{suffix}"
    if (
        parts.scheme != "https"
        or port == 0
        or not parts.hostname
        or not re.fullmatch(rf"[a-z0-9-]+\.[a-z0-9-]+\.{re.escape(domain)}", parts.hostname)
        or parts.username is not None
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise BackendError("use an HTTPS AWS Neptune hostname in PARITY_NEPTUNE_REGION with no path or credentials")
    return f"https://{parts.hostname}:{port}"


def session_for(ctx: BackendContext) -> boto3.Session:
    return ctx.resources.get(
        "aws-session", lambda: boto3.Session(region_name=ctx.settings.neptune_region), lambda _: None
    )


def data_client(ctx: BackendContext) -> Any:
    settings = ctx.settings
    endpoint = endpoint_url(settings)
    return ctx.resources.get(
        "neptune-data-client",
        lambda: session_for(ctx).client(
            "neptunedata",
            endpoint_url=endpoint,
            config=Config(
                connect_timeout=settings.connect_timeout_seconds,
                read_timeout=settings.query_timeout_seconds,
                retries={"total_max_attempts": 1},
            ),
        ),
        lambda client: client.close(),
    )


def engine_status(ctx: BackendContext) -> dict[str, Any]:
    try:
        status: dict[str, Any] = data_client(ctx).get_engine_status()
    except ClientError as exc:
        code = exc.response["Error"]["Code"]
        raise BackendError(f"Neptune engine status failed ({code})") from exc
    except BotoCoreError as exc:
        raise BackendError(f"Neptune engine status failed ({type(exc).__name__})") from exc
    return {
        key: status[key]
        for key in ("status", "role", "dbEngineVersion", "gremlin", "opencypher", "features")
        if key in status
    }


class NeptuneGremlin(GremlinAdapter):
    def __init__(self, ctx: BackendContext) -> None:
        settings = ctx.settings
        url = "wss://" + endpoint_url(settings).removeprefix("https://") + "/gremlin"
        self._seed_empty = settings.neptune_seed_empty
        session = session_for(ctx)

        def headers() -> dict[str, str]:
            try:
                credentials = session.get_credentials()
                if credentials is None:
                    raise BackendError("no AWS credentials available for Neptune")
                return SigV4HandshakeSigner(url, settings.neptune_region, credentials.get_frozen_credentials())()
            except BotoCoreError as exc:
                raise BackendError(f"could not resolve AWS credentials ({type(exc).__name__})") from exc

        super().__init__(
            url,
            settings.query_timeout_seconds,
            lambda: f"Amazon Neptune {engine_status(ctx)['dbEngineVersion']} (Gremlin over TLS with IAM)",
            name="neptune-gremlin",
            headers=headers,
            retry_attempts=settings.retry_attempts,
            retry_base_delay=settings.retry_base_delay_seconds,
        )

    def load(self, seed: Seed) -> None:
        if not self._seed_empty:
            raise BackendError("set PARITY_NEPTUNE_SEED_EMPTY=true to seed an empty Phase 2 cluster")
        super().load(seed)

    def _prepare_seed(self, g: Any) -> None:
        if g.V().limit(1).has_next():
            raise BackendError("the Neptune cluster is not empty; seed a new Phase 2 cluster")

    def _seed_id(self, step: Any, graph_id: str) -> Any:
        # Gremlin traversals use the element ID. Cypher uses the shared logical ID property.
        return super()._seed_id(step, graph_id).property("id", graph_id)


GREMLIN_SPEC = BackendSpec(
    name="neptune-gremlin",
    factory=NeptuneGremlin,
    description="Real Amazon Neptune Database over IAM-signed Gremlin WebSocket",
)
