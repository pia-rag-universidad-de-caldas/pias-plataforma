"""POST /documents/search (feature 057): the chunked documents whose course matches the words of a text. Read only.

consultas asks it with the question, to search only the chunks of the course the question names."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from data.api.dependencies import Graph
from data.api.schemas import NEO4J_DOWN, DocumentHit, DocumentSearch, error
from data.models import GraphRow
from data.repository.document_repository import DocumentRepository

router = APIRouter(prefix="/documents", tags=["documents"])

MAX_K = 50
MAX_TEXT = 2000


def _repository(graph: Graph) -> DocumentRepository:
    return DocumentRepository(graph)


Documents = Annotated[DocumentRepository, Depends(_repository)]


def _text(row: GraphRow, key: str) -> str | None:
    value = row.get(key)
    return None if value is None else str(value)


def _hit(row: GraphRow) -> DocumentHit:
    score = row["score"]
    return DocumentHit(
        sha256=str(row["sha256"]),
        score=float(score) if isinstance(score, (int, float)) else 0.0,
        name=_text(row, "name"),
        activity_code=_text(row, "activity_code"),
        origin=_text(row, "origin"),
        code=_text(row, "code"),
    )


@router.post("/search", responses={422: error("k or text out of range"), 503: error(NEO4J_DOWN)})
def search(documents: Documents, body: DocumentSearch) -> list[DocumentHit]:
    """The chunked documents whose course (name or code, as embeddings read them from the PIAA's header) best match
    the words of `text`, best first (Lucene's score: only comparable within one answer). Empty if none matches or no
    document has its course yet (embedded before feature 057)."""
    if not 1 <= body.k <= MAX_K:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"k must be between 1 and {MAX_K}")
    if len(body.text) > MAX_TEXT:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"text can't have more than {MAX_TEXT} characters")
    return [_hit(row) for row in documents.search(body.text, body.k)]
