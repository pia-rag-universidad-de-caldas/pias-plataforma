"""SimilarFinder (feature 065): the official documents most similar to a document, or to the picture of one.

    file → parsing (POST /parsing/preview: a picture with OCR) → is a picture a document? (else 422)
         → its pieces → embeddings (POST /embeddings/vectors) → data (POST /data/vectors/search, one per piece)
         → data (GET /data/documents/outlines: the titles of every document) → the scores (similarity.py)

Nothing is stored: neither the file, nor the search.
"""

import time
from collections.abc import Callable

from consultas.config import MAX_SIMILAR_BYTES, MAX_SIMILAR_K, MAX_SIMILAR_PIECES, MAX_TEXTS, PIECE_K, SIMILAR_K
from consultas.models import (
    InvalidQuestion,
    Outlines,
    Previewer,
    Retriever,
    SimilarFile,
    SimilarRequest,
    SimilarResult,
    SimilarSeconds,
    Source,
    Vectors,
)

from .attachments import pieces, spread
from .similarity import characters, check_document, file_kind, guessed_titles, outline, ranked

# What is embedded first to know the active model and its limit (its vector isn't used).
_PROBE = "documento"


def _titles(headings: list[list[str]]) -> list[str]:
    """The last title of each section, without the same one twice in a row (as data gives the corpus's)."""
    found: list[str] = []
    for path in headings:
        if path and (not found or found[-1] != path[-1]):
            found.append(path[-1])
    return found


class SimilarFinder:
    def __init__(
        self,
        previewer: Previewer,
        vectors: Vectors,
        retriever: Retriever,
        outlines: Outlines,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.previewer = previewer
        self.vectors = vectors
        self.retriever = retriever
        self.outlines = outlines
        self.clock = clock

    def find(self, request: SimilarRequest) -> SimilarResult:
        file = request.file
        k = request.k if request.k is not None else SIMILAR_K
        if not 1 <= k <= MAX_SIMILAR_K:
            raise InvalidQuestion(f"k goes from 1 to {MAX_SIMILAR_K}, not {k}")
        kind = file_kind(file)
        if not file.content:
            raise InvalidQuestion(f"{file.name!r} is empty")
        if len(file.content) > MAX_SIMILAR_BYTES:
            raise InvalidQuestion(f"a file to compare weighs at most {MAX_SIMILAR_BYTES // 2**20} MiB")
        started = self.clock()
        document = self.previewer.preview(file.name, file.mime, file.content)
        read = characters(" ".join(f"{' '.join(s.headings)} {s.text}" for s in document.sections))
        check_document(kind, file.name, read)
        titles = _titles([s.headings for s in document.sections]) or guessed_titles(
            "\n".join(s.text for s in document.sections)
        )
        after_read = self.clock()
        probe = self.vectors.question(_PROBE)
        found = pieces(document.sections, probe.max_tokens)
        texts = spread(found, MAX_SIMILAR_PIECES)
        searches: list[list[Source]] = []
        for start in range(0, len(texts), MAX_TEXTS):
            batch = self.vectors.texts(texts[start : start + MAX_TEXTS], probe.model, probe.max_tokens)
            searches += [self.retriever.search(probe.index, vector, PIECE_K) for vector in batch.vectors]
        documents = ranked(outline(titles), self.outlines.outlines(), searches, k, request.order)
        finished = self.clock()
        return SimilarResult(
            SimilarFile(file.name, kind, document.pages, document.truncated or len(texts) < len(found), read, titles),
            documents,
            probe.model,
            SimilarSeconds(round(after_read - started, 3), round(finished - after_read, 3)),
        )
