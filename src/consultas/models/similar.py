"""Similar documents (feature 065): a document, or the picture of one, against the official corpus, by content (the
vectors of its pieces against the chunks) and by structure (its titles against each document's outline). Nothing of
it is stored."""

from dataclasses import dataclass, field
from enum import StrEnum

from .concepts import Attachment, AttachmentKind


class SimilarOrder(StrEnum):
    COMBINED = "combined"
    CONTENT = "content"
    STRUCTURE = "structure"


@dataclass(frozen=True)
class DocumentOutline:
    """A chunked document of the corpus and its outline (GET /data/documents/outlines): the last title of each of its
    sections, in order."""

    sha256: str
    name: str | None  # its course (actividad, feature 057)
    activity_code: str | None
    origin: str | None
    code: str | None  # its PIAA
    headings: list[str]


@dataclass(frozen=True)
class SimilarRequest:
    file: Attachment
    k: int | None = None  # None: SIMILAR_K
    order: SimilarOrder = SimilarOrder.COMBINED


@dataclass(frozen=True)
class SimilarFile:
    """The uploaded file as it was read."""

    name: str
    kind: AttachmentKind
    pages: int
    truncated: bool  # only its first pages were read, or only some of its pieces searched
    characters: int  # letters and numbers read
    headings: list[str]  # its titles, in order (what its structure is compared with)


@dataclass(frozen=True)
class ChunkMatch:
    """A chunk of a similar document that is close to some piece of the file."""

    text: str
    headings: list[str]
    pages: list[int]
    score: float  # cosine


@dataclass(frozen=True)
class SimilarScores:
    content: float  # 0–1: mean over the file's pieces of the best cosine of a chunk of the document
    structure: float  # 0–1: how much of the two outlines is the same, in the same order
    combined: float


@dataclass(frozen=True)
class SimilarDocument:
    sha256: str
    name: str | None
    activity_code: str | None
    origin: str | None
    code: str | None
    scores: SimilarScores
    matches: list[ChunkMatch] = field(default_factory=list)
    shared_headings: list[str] = field(default_factory=list)  # normalized, in the file's order


@dataclass(frozen=True)
class AttachmentSimilar:
    """In the chat: the official documents most similar to one attached document (or picture of one)."""

    name: str  # the attachment's
    documents: list[SimilarDocument]


@dataclass(frozen=True)
class SimilarSeconds:
    read: float  # parsing
    search: float  # embeddings, data and the scores


@dataclass(frozen=True)
class SimilarResult:
    file: SimilarFile
    documents: list[SimilarDocument]
    model: str  # the embeddings model of the content
    seconds: SimilarSeconds


# Feature 066: a document the question names, read whole; and the documents that follow a structure.


@dataclass(frozen=True)
class SectionText:
    headings: list[str]
    texts: list[str]  # its chunks' text, in order


@dataclass(frozen=True)
class DocumentText:
    """A chunked document of the corpus, read whole (GET /data/documents/{sha256}/text)."""

    sha256: str
    name: str | None
    origin: str | None
    code: str | None
    sections: list[SectionText]


@dataclass(frozen=True)
class SparseDocument:
    """A chunked document with little text under each title (POST /data/documents/sparse)."""

    sha256: str
    name: str | None
    origin: str | None
    code: str | None
    sections: int
    max_lines: int


class ListingKind(StrEnum):
    SPARSE = "sparse"  # little text under each title
    STRUCTURE = "structure"  # the same titles as a document


@dataclass(frozen=True)
class ListedDocument:
    sha256: str
    name: str | None
    origin: str | None
    code: str | None
    detail: str  # why it is in the list, in Spanish


@dataclass(frozen=True)
class DocumentListing:
    """Every document that follows a structure the question asked for (feature 066): exact, from data, no LLM."""

    kind: ListingKind
    criteria: str  # in Spanish: what they follow
    total: int
    documents: list[ListedDocument]  # at most MAX_LISTED
