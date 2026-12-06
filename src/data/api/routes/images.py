"""The pictures of the courses (feature 064): POST /images/search (the closest to a vector, from a text or an image)
and POST /images/by-documents (those of the courses of some documents). Read only: imagenes writes them with
POST /batch, like any node, and creates their index with PUT /vectors/indexes/{name}.

    (:IMAGEN)-[:ILUSTRA]->(:ASIGNATURA)-[:PERTENECE]->(:PIAA)-[:ES]->(:JSON)

No model nor dimension is written here: the index (and with it the vector property) comes from whoever asks.
"""

from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from data.api.dependencies import Graph
from data.api.schemas import NEO4J_DOWN, ImageHit, ImageSearch, ImagesOfDocuments, error
from data.models import GraphError, GraphRow, GraphValue, Label
from data.repository.cypher import integer
from data.repository.image_repository import ImageRepository
from data.repository.vector_repository import VectorRepository
from data.schema.vector_rules import MAX_DIMENSIONS, valid_index_name

router = APIRouter(prefix="/images", tags=["images"])

MAX_K = 100
MAX_DOCUMENTS = 200  # of a search over some documents: an exact search reads the images of their courses
_NOT_FOUND = "there is no vector index with that name (no image was embedded with that model yet)"


def _images(graph: Graph) -> ImageRepository:
    return ImageRepository(graph)


def _vectors(graph: Graph) -> VectorRepository:
    return VectorRepository(graph)


Images = Annotated[ImageRepository, Depends(_images)]
Vectors = Annotated[VectorRepository, Depends(_vectors)]


def _texts(value: GraphValue) -> list[str]:
    items = value if isinstance(value, Sequence) and not isinstance(value, str) else []
    return [str(v) for v in items if v is not None]


def _text(row: GraphRow, key: str) -> str | None:
    value = row.get(key)
    return None if value is None else str(value)


def _hit(row: GraphRow) -> ImageHit:
    score = row.get("score")
    if score is not None and not isinstance(score, (int, float)):
        raise GraphError(f"expected a score and got {score!r}")
    return ImageHit(
        id=str(row["id"]),
        score=None if score is None else float(score),
        name=str(row.get("name") or row["id"]),
        file=_text(row, "file"),
        mime=_text(row, "mime"),
        description=_text(row, "description"),
        courses=_texts(row.get("courses")),
        course_names=_texts(row.get("course_names")),
        sha256s=_texts(row.get("sha256s")),
    )


def _k(k: int) -> None:
    if not 1 <= k <= MAX_K:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"k must be between 1 and {MAX_K}")


def _documents(sha256s: list[str]) -> None:
    if not 1 <= len(sha256s) <= MAX_DOCUMENTS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"sha256s must have 1 to {MAX_DOCUMENTS} documents")


@router.post(
    "/search",
    responses={
        404: error(_NOT_FOUND),
        422: error("not an IMAGEN index, a vector of other dimensions, k or sha256s out of range"),
        503: error(NEO4J_DOWN),
    },
)
def search(images: Images, vectors: Vectors, body: ImageSearch) -> list[ImageHit]:
    """The images closest to the vector (of a text or of an image, by the same multimodal model), best first, each
    with its courses and the documents of their PIAA. With `sha256s`, only the images of the courses of those
    documents, by the index's vectors: an exact search, with the same score."""
    _k(body.k)
    if not 1 <= len(body.vector) <= MAX_DIMENSIONS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"the vector must have 1 to {MAX_DIMENSIONS} values")
    found = vectors.find(body.index) if valid_index_name(body.index) else None
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"there is no vector index {body.index!r}")
    if found["label"] != Label.IMAGEN.value:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"the search reads {Label.IMAGEN}: not that index")
    if len(body.vector) != integer(found["dimensions"]):  # Neo4j would refuse it, and that would be a 503
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"the index has {found['dimensions']} dimensions")
    if body.sha256s is None:
        rows = images.search(body.index, body.vector, body.k)
    else:
        _documents(body.sha256s)
        rows = images.search_documents(str(found["property"]), body.vector, body.k, body.sha256s)
    return [_hit(row) for row in rows]


@router.post(
    "/by-documents",
    responses={422: error("k or sha256s out of range"), 503: error(NEO4J_DOWN)},
)
def by_documents(images: Images, body: ImagesOfDocuments) -> list[ImageHit]:
    """The images of the courses of these documents (no score), each with the documents of the list its courses
    reach: whoever asks orders them (consultas, by the chunks a text found in those documents)."""
    _k(body.k)
    _documents(body.sha256s)
    return [_hit(row) for row in images.of_documents(body.sha256s, body.k)]
