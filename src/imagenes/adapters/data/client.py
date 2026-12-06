"""DataClient: the routes of data that imagenes uses.

    GET    {data}/documents/courses                       (the course of each PIAA document)
    GET    {data}/nodes/{label}?page&per_page&omit=...     GET {data}/nodes/{label}/{id}[?omit=...]
    DELETE {data}/nodes/{label}/{id}
    POST   {data}/batch                                   (the courses, each picture with its vector, the records)
    PUT    {data}/vectors/indexes/{name}                  (the index of the pictures)

A 404 is None; another 4xx is an ImageError (data refused it); data down (network, timeout, 5xx) is UpstreamDown.
"""

from collections.abc import Iterator, Mapping, Sequence

import httpx

from common.http import BaseHttpClient, ErrorPolicy, Json, QueryParams, paginate, segment
from imagenes.config import MAX_PER_PAGE
from imagenes.models import GraphBatch, GraphLabel, ImageError, NodeKey, UpstreamDown, VectorIndexSpec

DATA_ERRORS = ErrorPolicy("data", UpstreamDown, ImageError)


def _key(key: NodeKey) -> dict[str, str]:
    return {"label": key.label.value, "id": key.id}


def batch_body(batch: GraphBatch) -> dict[str, object]:
    """The body of POST /data/batch."""
    return {
        "nodes": [{**_key(n.key), "properties": dict(n.properties), "mode": n.mode.value} for n in batch.nodes],
        "relationships": [
            {"type": r.type.value, "source": _key(r.source), "target": _key(r.target), "properties": {}}
            for r in batch.links
        ],
    }


def properties(node: Json) -> Mapping[str, Json] | None:
    """The properties of a node as data answers it ({label, id, properties}); None if it isn't one."""
    if not isinstance(node, Mapping):
        return None
    found = node.get("properties")
    return found if isinstance(found, Mapping) else {}


def _omit(omit: Sequence[str]) -> QueryParams:
    return tuple(("omit", name) for name in omit)


class DataClient(BaseHttpClient):
    """`path`: data's prefix in the server (/data)."""

    def __init__(self, client: httpx.Client, path: str) -> None:
        super().__init__(client, path, DATA_ERRORS)

    def courses(self) -> list[Json]:
        found = self._get("/documents/courses")
        if not isinstance(found, list):
            raise UpstreamDown(f"data has no {self._path}/documents/courses route (feature 064)")
        return found

    def node(self, label: GraphLabel, id: str, omit: Sequence[str] = ()) -> Mapping[str, Json] | None:
        """The properties of the node; None if there is none."""
        return properties(self._get(f"/nodes/{label.value}/{segment(id)}", _omit(omit) or None))

    def nodes(self, label: GraphLabel, omit: Sequence[str] = ()) -> Iterator[tuple[str, Mapping[str, Json]]]:
        """(id, properties) of every node of the label, a page at a time."""

        def page(number: int) -> Json:
            return self._get(f"/nodes/{label.value}", (("page", number), ("per_page", MAX_PER_PAGE), *_omit(omit)))

        for body in paginate(page, "pages", UpstreamDown):
            for node in body.get("nodes") or []:
                found = properties(node)
                if found is not None and "id" in node:
                    yield str(node["id"]), found

    def save(self, batch: GraphBatch) -> None:
        """All of it or nothing; a 4xx (outside the schema, a missing end...) is an ImageError."""
        if self._request("POST", "/batch", body=batch_body(batch)) is None:
            raise UpstreamDown(f"data has no {self._path}/batch route")

    def delete(self, label: GraphLabel, id: str) -> bool:
        return self._request("DELETE", f"/nodes/{label.value}/{segment(id)}") is not None

    def ensure_index(self, index: VectorIndexSpec) -> None:
        """Any refusal is the machine's, not a picture's: a 409 (an index with that name and another definition) or
        a 422 would make every picture fail the same way."""
        route = f"/vectors/indexes/{segment(index.name)}"
        body = {"label": index.label, "property": index.property, "dimensions": index.dimensions}
        response = self._send("PUT", route, body=body)
        if not response.is_success:
            raise UpstreamDown(str(self._rejected("PUT", route, response)))
