"""The rules of similar documents (feature 065), without I/O: what an uploaded file is, whether a picture is of a
document, how titles are compared and how the two scores of each document of the corpus are computed.

    content(d)   = (1/P) · Σ over the P pieces of the file of the best cosine of a chunk of d that piece found (0 if
                   none): a document close to the whole file, not to one paragraph of it
    structure(d) = difflib's ratio of the two outlines, normalized (2 · titles in common, in order / all the titles)
    combined(d)  = CONTENT_WEIGHT · content + (1 - CONTENT_WEIGHT) · structure
"""

import re
import unicodedata
from collections.abc import Sequence
from difflib import SequenceMatcher

from consultas.config import CONTENT_WEIGHT, DOCUMENT_TYPES, MAX_MATCHES, MIN_DOCUMENT_CHARACTERS, SIMILAR_IMAGE_TYPES
from consultas.models import (
    Attachment,
    AttachmentKind,
    ChunkMatch,
    DocumentOutline,
    InvalidQuestion,
    PreviewedDocument,
    SimilarDocument,
    SimilarOrder,
    SimilarScores,
    Source,
)

# A title's numbering: "I.", "IV)", "3.", "3.2.1", "a)", "1 -"; one or more, at its start.
_NUMBERING = re.compile(r"^\s*(?:(?:\d+(?:\.\d+)*|[ivxlcdm]+|[a-z])\s*[.)\-:]\s*)+")
_NOT_WORD = re.compile(r"[^0-9a-z]+")
_UPPER = "A-ZÁÉÍÓÚÜÑ"
# A numbered title inside a paragraph, as OCR joins a page's lines: "II. CONTENIDO PROGRAMATICO Enzimas..." → the words
# in capitals after the numbering.
_NUMBERED_TITLE = re.compile(rf"(?:^|\s)(?:[IVXLC]+|\d+(?:\.\d+)*)[.)]\s+((?:[{_UPPER}]{{2,}}\b\s*)+)")
MAX_TITLE = 80  # characters of a line in capitals that is taken as a title
# The upload date the corpus puts before a file's name: "2025-01-24-07.58.25.000000_".
_DATE_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}-[\d.]+_")


def _extension(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def file_name(origin: str | None) -> str:
    """A file's name without its folders nor the corpus's date prefix: what names a document without its course."""
    name = (origin or "").replace("\\", "/").rsplit("/", 1)[-1]
    return _DATE_PREFIX.sub("", name)


def document_label(name: str | None, origin: str | None, sha256: str) -> str:
    """How a document is named to a person: its course, or else its file's name, or else its sha256."""
    return name or file_name(origin) or sha256


def file_kind(file: Attachment) -> AttachmentKind:
    """A document (pdf, docx, doc) or a picture of one, by its MIME type or its extension; InvalidQuestion if
    neither."""
    mime = file.mime.split(";", 1)[0].strip().lower()
    extension = _extension(file.name)
    if mime in DOCUMENT_TYPES.values() or extension in DOCUMENT_TYPES:
        return AttachmentKind.DOCUMENT
    if mime in SIMILAR_IMAGE_TYPES.values() or extension in SIMILAR_IMAGE_TYPES:
        return AttachmentKind.IMAGE
    accepted = ", ".join([*DOCUMENT_TYPES, *SIMILAR_IMAGE_TYPES])
    raise InvalidQuestion(f"{file.name!r} ({file.mime}) can't be compared: only {accepted}")


def characters(text: str) -> int:
    """The letters and numbers of a text: what OCR really read (not spaces nor stray marks)."""
    return sum(1 for c in text if c.isalnum())


def check_document(kind: AttachmentKind, name: str, read: int) -> None:
    """InvalidQuestion if the file gave no text, or if a picture gave too little to be a document."""
    if kind is AttachmentKind.IMAGE and read < MIN_DOCUMENT_CHARACTERS:
        raise InvalidQuestion(
            f"the image {name!r} doesn't look like a document: only {read} letters or numbers could be read in it "
            f"(at least {MIN_DOCUMENT_CHARACTERS}); send a photo or a scan of a page of text"
        )
    if read == 0:
        raise InvalidQuestion(f"no text could be read in {name!r}")


def normalized(title: str) -> str:
    """A title as it is compared: lowercase, without accents, without its numbering nor signs."""
    plain = unicodedata.normalize("NFKD", title.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    plain = _NUMBERING.sub("", plain)
    return " ".join(_NOT_WORD.sub(" ", plain).split())


def outline(headings: Sequence[str]) -> list[str]:
    """The titles normalized, without empty ones nor the same one twice in a row."""
    found: list[str] = []
    for title in headings:
        plain = normalized(title)
        if plain and (not found or found[-1] != plain):
            found.append(plain)
    return found


def document_titles(document: PreviewedDocument) -> list[str]:
    """The last title of each section of a document read by parsing, without the same one twice in a row (as data
    gives the corpus's outlines)."""
    found: list[str] = []
    for section in document.sections:
        if section.headings and (not found or found[-1] != section.headings[-1]):
            found.append(section.headings[-1])
    return found


def _upper_line(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 3 and len(line) <= MAX_TITLE and all(c.isupper() for c in letters)


def guessed_titles(text: str) -> list[str]:
    """The titles of a text whose reader found none (a photo read by OCR, a Word without styles): its lines in
    capitals and the numbered runs in capitals inside a line, in order."""
    found: list[str] = []
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if _upper_line(line):
            found.append(line)
            continue
        found += [" ".join(match.group(1).split()) for match in _NUMBERED_TITLE.finditer(line)]
    return found


def structure(file: Sequence[str], document: Sequence[str]) -> float:
    """0–1: how much of the two outlines (already normalized) is the same, in the same order; 0 if one has none."""
    if not file or not document:
        return 0.0
    return SequenceMatcher(None, list(file), list(document), autojunk=False).ratio()


def shared(file: Sequence[str], document: Sequence[str]) -> list[str]:
    """The titles both outlines have in the same order, in the file's order."""
    blocks = SequenceMatcher(None, list(file), list(document), autojunk=False).get_matching_blocks()
    return [title for block in blocks for title in file[block.a : block.a + block.size]]


def content_scores(searches: Sequence[Sequence[Source]]) -> tuple[dict[str, float], dict[str, list[Source]]]:
    """For each document some piece found: its content score and its chunks found, best first, each one once."""
    if not searches:
        return {}, {}
    total: dict[str, float] = {}
    chunks: dict[str, dict[str, Source]] = {}
    for found in searches:
        best: dict[str, float] = {}
        for source in found:
            best[source.sha256] = max(best.get(source.sha256, 0.0), source.score)
            seen = chunks.setdefault(source.sha256, {})
            if source.id not in seen or source.score > seen[source.id].score:
                seen[source.id] = source
        for sha256, score in best.items():
            total[sha256] = total.get(sha256, 0.0) + score
    scores = {sha256: value / len(searches) for sha256, value in total.items()}
    ordered = {sha256: sorted(found.values(), key=lambda s: (-s.score, s.id)) for sha256, found in chunks.items()}
    return scores, ordered


def _match(source: Source) -> ChunkMatch:
    return ChunkMatch(source.text, source.headings, source.pages, round(source.score, 4))


def _key(order: SimilarOrder, scores: SimilarScores) -> tuple[float, float]:
    if order is SimilarOrder.CONTENT:
        return scores.content, scores.combined
    if order is SimilarOrder.STRUCTURE:
        return scores.structure, scores.combined
    return scores.combined, scores.content


def ranked(
    file_outline: Sequence[str],
    outlines: Sequence[DocumentOutline],
    searches: Sequence[Sequence[Source]],
    k: int,
    order: SimilarOrder = SimilarOrder.COMBINED,
) -> list[SimilarDocument]:
    """The k documents most similar to the file, by `order`; a document with both scores at 0 is never one."""
    content, chunks = content_scores(searches)
    known = {o.sha256: o for o in outlines}
    for sha256, found in chunks.items():  # found by its content but not in the outlines (data changed in between)
        if sha256 not in known:
            first = found[0]
            known[sha256] = DocumentOutline(sha256, first.activity, None, first.origin, first.code, [])
    documents: list[SimilarDocument] = []
    for sha256, document in known.items():
        theirs = outline(document.headings)
        form = structure(file_outline, theirs)
        text = content.get(sha256, 0.0)
        if form == 0.0 and text == 0.0:
            continue
        scores = SimilarScores(
            round(text, 4), round(form, 4), round(CONTENT_WEIGHT * text + (1 - CONTENT_WEIGHT) * form, 4)
        )
        documents.append(
            SimilarDocument(
                sha256,
                document.name,
                document.activity_code,
                document.origin,
                document.code,
                scores,
                [_match(s) for s in chunks.get(sha256, [])[:MAX_MATCHES]],
                shared(file_outline, theirs) if form else [],
            )
        )
    documents.sort(key=lambda d: (*(-v for v in _key(order, d.scores)), d.sha256))
    return documents[:k]
