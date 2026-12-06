"""The ports of imagenes over data: the courses it reads, the pictures it writes and the record of its runs."""

from imagenes.models import (
    CourseRow,
    GraphBatch,
    GraphLabel,
    GraphNode,
    NodeKey,
    RunProperties,
    StoredImage,
    VectorIndexSpec,
)

from . import mappers as to
from .client import DataClient

HEAVY = ("contenido", "embedding")  # a picture's file (base64) and every vector: what listing them doesn't need


class HttpCourseSource:
    def __init__(self, data: DataClient) -> None:
        self._data = data

    def courses(self) -> list[CourseRow]:
        return [row for row in (to.course_row(raw) for raw in self._data.courses()) if row is not None]


class HttpImageStore:
    """ImageStore: the pictures and their index, in data."""

    def __init__(self, data: DataClient) -> None:
        self._data = data

    def stored(self) -> list[StoredImage]:
        return [to.stored_image(id, raw) for id, raw in self._data.nodes(GraphLabel.IMAGEN, HEAVY)]

    def ensure_index(self, index: VectorIndexSpec) -> None:
        self._data.ensure_index(index)

    def save(self, batch: GraphBatch) -> None:
        self._data.save(batch)

    def delete(self, id: str) -> bool:
        return self._data.delete(GraphLabel.IMAGEN, id)

    def content(self, id: str) -> tuple[str, bytes] | None:
        raw = self._data.node(GraphLabel.IMAGEN, id, ("embedding",))
        return None if raw is None else to.content(raw)


class GraphRunStore:
    """Each run is a CORRIDA_IMAGENES node, written again (merge) whenever it changes."""

    def __init__(self, data: DataClient) -> None:
        self._data = data

    def save(self, id: str, status: str, requested: str, detail: str) -> None:
        properties: RunProperties = {"estado": status, "inicio": requested, "detalle": detail}
        self._data.save(GraphBatch([GraphNode(NodeKey(GraphLabel.CORRIDA_IMAGENES, id), properties)]))

    def details(self) -> list[str]:
        found = (to.text(raw, "detalle") for _, raw in self._data.nodes(GraphLabel.CORRIDA_IMAGENES))
        return [detail for detail in found if detail is not None]

    def detail(self, id: str) -> str | None:
        raw = self._data.node(GraphLabel.CORRIDA_IMAGENES, id)
        return None if raw is None else to.text(raw, "detalle")
