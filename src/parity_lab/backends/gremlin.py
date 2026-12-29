"""Gremlin backend for any TinkerPop-compatible endpoint: Gremlin Server, the Floci Neptune emulator, or Neptune."""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import aiohttp
from gremlin_python.driver.aiohttp.transport import AiohttpTransport
from gremlin_python.driver.driver_remote_connection import DriverRemoteConnection
from gremlin_python.process.anonymous_traversal import traversal
from gremlin_python.process.graph_traversal import __
from gremlin_python.process.traversal import P, T

from parity_lab.backends.gremlin_forms import GREMLIN_FORMS, GremlinQuery
from parity_lab.backends.registry import BackendContext, BackendSpec
from parity_lab.model import Row, Seed
from parity_lab.ports import BackendError, QueryNotAvailable
from parity_lab.questions import Question
from parity_lab.resilience import retry_call

HeaderProvider = Callable[[], dict[str, str]]
# Network-level failures worth a retry on idempotent work. Server-side query errors are not retried.
TRANSIENT: tuple[type[BaseException], ...] = (OSError, aiohttp.ClientError)


class _GremlinTransport(AiohttpTransport):  # type: ignore[misc]  # gremlinpython is untyped
    """Close a failed WebSocket handshake before the driver loses the transport."""

    def connect(self, url: str, headers: Mapping[str, str] | list[tuple[str, str]] | None = None) -> None:
        try:
            super().connect(url, headers)
        except BaseException:
            # The driver only closes initialized connections. A failed handshake
            # already owns a session and loop, so release both before retrying.
            self.close()
            raise


class GremlinAdapter:
    """Talks Gremlin over WebSocket. Which endpoint, and how the handshake is signed, are injected."""

    def __init__(
        self,
        url: str | Callable[[], str],
        timeout: float,
        version: str | Callable[[], str],
        *,
        name: str = "gremlin",
        forms: Mapping[str, GremlinQuery] = GREMLIN_FORMS,
        headers: HeaderProvider | None = None,
        retry_attempts: int = 3,
        retry_base_delay: float = 0.2,
    ) -> None:
        self.name = name
        self._url = url
        self._timeout_ms = int(timeout * 1000)
        self._version = version
        self._forms = forms
        self._headers = headers
        self._connection: Any = None
        self._attempts = retry_attempts
        self._base_delay = retry_base_delay

    def _connect(self) -> Any:
        headers = self._headers() if self._headers else None
        url = self._url() if callable(self._url) else self._url
        return DriverRemoteConnection(url, "g", headers=headers, transport_factory=_GremlinTransport)

    def _g(self) -> Any:
        if self._connection is None:
            try:
                self._connection = retry_call(
                    self._connect,
                    attempts=self._attempts,
                    base_delay=self._base_delay,
                    retry_on=TRANSIENT,
                    what=f"{self.name} connect",
                )
            except BackendError:
                raise
            except Exception as exc:
                raise BackendError(f"{self.name} is not reachable") from exc
        return traversal().with_(self._connection).with_("evaluationTimeout", self._timeout_ms)

    def _reset(self) -> None:
        with contextlib.suppress(Exception):  # best effort before a reconnect
            self.close()

    def _read(self, fn: Callable[[Any], Any]) -> Any:
        """Run an idempotent read, reconnecting and retrying on network-level failures only."""

        def attempt() -> Any:
            try:
                return fn(self._g())
            except TRANSIENT:
                self._reset()
                raise

        try:
            return retry_call(
                attempt,
                attempts=self._attempts,
                base_delay=self._base_delay,
                retry_on=TRANSIENT,
                what=f"{self.name} read",
            )
        except TRANSIENT as exc:
            raise BackendError(f"{self.name} is not reachable") from exc

    def supports(self, question: Question) -> bool:
        return question.id in self._forms

    def _prepare_seed(self, g: Any) -> None:
        g.V().drop().iterate()

    def _seed_id(self, step: Any, graph_id: str) -> Any:
        return step.property(T.id, graph_id)

    def load(self, seed: Seed) -> None:
        g = self._g()
        try:
            self._prepare_seed(g)
            for grp in seed.groups:
                self._seed_id(g.add_v("Group"), grp.id).property("name", grp.name).iterate()
            for d in seed.documents:
                (
                    self._seed_id(g.add_v("Document"), d.id)
                    .property("title", d.title)
                    .property("owner", d.owner)
                    .property("region", d.region)
                    .property("reviewed", d.reviewed)
                    .iterate()
                )
            # Embeddings are not loaded: vector search is out of scope for Neptune Database.
            for p in seed.passages:
                self._seed_id(g.add_v("Passage"), p.id).property("page", p.page).property("text", p.text).iterate()
            for e in seed.entities:
                self._seed_id(g.add_v("Entity"), e.id).property("name", e.name).property("kind", e.kind).iterate()
            for c in seed.communities:
                self._seed_id(g.add_v("Community"), c.id).property("name", c.name).iterate()

            def edge(label: str, source: str, target: str, edge_id: str, **props: Any) -> None:
                t = self._seed_id(g.V(source).add_e(label).to(__.V(target)), edge_id)
                for key, value in props.items():
                    t = t.property(key, value)
                t.iterate()

            for group_id, doc_id in seed.group_reads():
                edge("CAN_READ", group_id, doc_id, f"{group_id}>{doc_id}")
            for p in seed.passages:
                edge("HAS_PASSAGE", p.doc, p.id, f"{p.doc}>{p.id}")
            for c in seed.communities:
                for member in c.members:
                    edge("IN_COMMUNITY", member, c.id, f"{member}>{c.id}")
            for passage_id, entity_id in seed.mentions():
                edge("MENTIONS", passage_id, entity_id, f"{passage_id}>{entity_id}")
            for f in seed.facts:
                edge(f.type, f.source, f.target, f.id, passage=f.passage, doc=f.doc)
        except BackendError:
            raise
        except Exception as exc:
            raise BackendError(f"{self.name} load failed: {type(exc).__name__}") from exc

    def readable_documents(self, groups: Sequence[str]) -> set[str]:
        if not groups:
            return set()
        try:
            ids = self._read(
                lambda g: (
                    g.V().has_label("Group").has("name", P.within(list(groups))).out("CAN_READ").id_().dedup().to_list()
                )
            )
        except BackendError:
            raise
        except Exception as exc:
            raise BackendError(f"{self.name} query failed: {type(exc).__name__}") from exc
        return {str(i) for i in ids}

    def run(self, question: Question, params: Mapping[str, Any]) -> list[Row]:
        form = self._forms.get(question.id)
        if form is None:
            raise QueryNotAvailable(f"{question.id} has no Gremlin form")
        try:
            rows: list[Row] = self._read(lambda g: form(g, dict(params)))
            return rows
        except BackendError:
            raise
        except Exception as exc:
            raise BackendError(f"{self.name} query failed: {type(exc).__name__}: {exc}") from exc

    def server_version(self) -> str:
        return self._version() if callable(self._version) else self._version

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None


def _gremlin_server(ctx: BackendContext) -> GremlinAdapter:
    s = ctx.settings
    version = f"Apache TinkerPop Gremlin Server {s.gremlin_server_version} (TinkerGraph)"
    return GremlinAdapter(
        s.gremlin_url,
        s.query_timeout_seconds,
        version,
        retry_attempts=s.retry_attempts,
        retry_base_delay=s.retry_base_delay_seconds,
    )


SPEC = BackendSpec(
    name="gremlin",
    factory=_gremlin_server,
    description="Apache TinkerPop Gremlin Server with TinkerGraph, the Gremlin level Neptune 1.5 supports",
)
