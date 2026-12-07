"""POST /documents/search (feature 057): the chunked documents whose course matches the words of a text; POST
/documents/select (feature 062): the documents of a universe (parsed or chunked) that follow a selection; GET
/documents/outlines (feature 065): the titles of each chunked document, in order; GET /documents/{sha256}/text (065):
one chunked document to read; POST /documents/sparse (066): those with little text under each title. Read only.

consultas asks the first with the question, to search only the chunks of the course the question names; the pipeline
asks the second which documents it hands to chunking and embeddings (data chooses nothing: it answers)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from data.api.dependencies import Graph, Paginated
from data.api.schemas import (
    NEO4J_DOWN,
    DocumentHit,
    DocumentOutline,
    DocumentSearch,
    DocumentSelect,
    DocumentText,
    FileSelection,
    OutlinePage,
    SelectedDocuments,
    SparseDocument,
    SparsePage,
    SparseQuery,
    TextChunk,
    TextSection,
    error,
)
from data.models import GraphRow
from data.repository.document_repository import DocumentRepository
from data.repository.document_selection import DocumentSelection, Universe, YearCount
from data.schema.selection_rules import Selection, selection_problem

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


def _headings(value: object) -> list[str]:
    return [str(h) for h in value if h is not None and str(h).strip()] if isinstance(value, list) else []


@router.get("/outlines", responses={503: error(NEO4J_DOWN)})
def outlines(documents: Documents, pagination: Paginated) -> OutlinePage:
    """The chunked documents, ordered by sha256, a page at a time, each one with its course, its file, its PIAA and its
    outline: the last title of each of its sections (SECCION), in order. consultas compares it with the titles of an
    uploaded document (feature 065)."""
    total = documents.count_outlines()
    rows = documents.outlines(pagination.skip, pagination.per_page)
    found = [
        DocumentOutline(
            sha256=str(row["sha256"]),
            name=_text(row, "name"),
            activity_code=_text(row, "activity_code"),
            origin=_text(row, "origin"),
            code=_text(row, "code"),
            headings=_headings(row.get("headings")),
        )
        for row in rows
    ]
    return OutlinePage(total=total, pages=-(-total // pagination.per_page), documents=found)


def _pages(value: object) -> list[int]:
    return [p for p in value if isinstance(p, int)] if isinstance(value, list) else []


def _section(value: object) -> TextSection:
    found = value if isinstance(value, dict) else {}
    chunks = found.get("chunks")
    return TextSection(
        headings=_headings(found.get("headings")),
        chunks=[
            TextChunk(id=str(c.get("id")), text=str(c.get("text") or ""), pages=_pages(c.get("pages")))
            for c in (chunks if isinstance(chunks, list) else [])
            if isinstance(c, dict)
        ],
    )


@router.get(
    "/{sha256}/text",
    responses={404: error("the document isn't chunked (or doesn't exist)"), 503: error(NEO4J_DOWN)},
)
def text(documents: Documents, sha256: str) -> DocumentText:
    """A chunked document to read (feature 065: the web chat shows it next to the attached one): its course, its
    file, its PIAA and the type of its file, and its sections (titles) with their chunks' text and pages, in order."""
    row = documents.text(sha256)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no chunked document has the sha256 {sha256!r}")
    sections = row.get("sections")
    return DocumentText(
        sha256=str(row["sha256"]),
        name=_text(row, "name"),
        activity_code=_text(row, "activity_code"),
        origin=_text(row, "origin"),
        code=_text(row, "code"),
        type=_text(row, "type"),
        sections=[_section(s) for s in (sections if isinstance(sections, list) else [])],
    )


def _count(row: GraphRow, key: str) -> int:
    value = row.get(key)
    return value if isinstance(value, int) else 0


@router.post("/sparse", responses={503: error(NEO4J_DOWN)})
def sparse(documents: Documents, body: SparseQuery) -> SparsePage:
    """The chunked documents with at least `min_sections` sections with a title and at most `max_lines` lines of text
    under each title (a line longer than `width` characters counts as several, as it would wrap): forms filled with
    titles only, the emptiest first, a page at a time. consultas answers with it «todos los documentos que solo tengan
    títulos y un par de renglones» (feature 066)."""
    rows = documents.sparse(body.max_lines, body.width, body.min_sections)
    start = (body.page - 1) * body.per_page
    found = [
        SparseDocument(
            sha256=str(row["sha256"]),
            name=_text(row, "name"),
            activity_code=_text(row, "activity_code"),
            origin=_text(row, "origin"),
            code=_text(row, "code"),
            sections=_count(row, "sections"),
            max_lines=_count(row, "max_lines"),
            lines=_count(row, "lines"),
        )
        for row in rows[start : start + body.per_page]
    ]
    return SparsePage(total=len(rows), pages=-(-len(rows) // body.per_page), documents=found)


def _selection(files: FileSelection) -> Selection:
    return Selection(
        all=files.all,
        sha256s=tuple(dict.fromkeys(files.sha256s)),
        pages=None if files.pages is None else (files.pages.start, files.pages.end),
        per_page=files.per_page,
        sample=files.sample,
        seed=files.seed,
        types=tuple(files.types),
        year=files.year,
        month=files.month,
        week=files.week,
    )


@router.post(
    "/select",
    responses={
        404: error("there is no chunking experiment with the id of exclude_experiment"),
        422: error(
            "the selection breaks a rule (exactly one mode, per_page only with pages...): the detail says which"
        ),
        503: error(NEO4J_DOWN),
    },
)
def select(graph: Graph, body: DocumentSelect) -> SelectedDocuments:
    """The documents of `universe` (`parsed`: JSON parseado or parcial; `chunked`: JSON fragmentado) that follow
    `files`, ordered by sha256: `all`; `sha256s` (only those of the universe); `pages` of `per_page` or a `sample` (with
    `seed` it repeats: ordered by the hash of seed + sha256), both after the filters (`types`, `year`, `month`, `week`:
    those of the document's RAW). `exclude_experiment`: without the documents that chunking experiment
    already has. The answer comes a page at a time (`page`, `per_page`); a sample without seed is drawn again on
    each request: ask for it in one page."""
    selection = _selection(body.files)
    problem = selection_problem(selection)
    if problem is not None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"files: {problem}")
    documents = DocumentSelection(graph)
    if body.exclude_experiment is not None and not documents.experiment_exists(body.exclude_experiment):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no chunking experiment with id {body.exclude_experiment!r}"
        )
    found = documents.select(body.universe, selection, body.exclude_experiment)
    start = (body.page - 1) * body.per_page
    return SelectedDocuments(
        total=len(found), sha256s=found[start : start + body.per_page], pages=-(-len(found) // body.per_page)
    )


@router.get("/periods", responses={404: error("there is no chunking experiment with that id"), 503: error(NEO4J_DOWN)})
def periods(graph: Graph, universe: Universe = "parsed", exclude_experiment: str | None = None) -> list[YearCount]:
    """The years, months and weeks of the documents of `universe` (those of their RAW), the newest year first, with how
    many documents each has: what `year`, `month` (1-12, from `mes` 03_Marzo) and `week` (Semana_02) of a selection
    can take. `exclude_experiment`: without the documents that chunking experiment already has."""
    documents = DocumentSelection(graph)
    if exclude_experiment is not None and not documents.experiment_exists(exclude_experiment):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, f"there is no chunking experiment with id {exclude_experiment!r}"
        )
    return documents.periods(universe, exclude_experiment)
