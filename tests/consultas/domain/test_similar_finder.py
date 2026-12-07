"""SimilarFinder (feature 065): parsing → embeddings → data, with fake ports; nothing is stored."""

from collections.abc import Sequence
from dataclasses import dataclass, field

import pytest

from consultas.domain import SimilarFinder
from consultas.models import (
    Attachment,
    AttachmentKind,
    CourseMatch,
    DocumentOutline,
    EmbeddingsExperiment,
    InvalidQuestion,
    PreviewedDocument,
    PreviewSection,
    QuestionVector,
    SimilarRequest,
    Source,
    TextVectors,
)

VECTOR = QuestionVector("modelo", 128, 2, "vec_fragmentos", "vec_exp", [1.0, 0.0])
PAGE = "El curso estudia las rutas metabólicas, las enzimas y la bioenergética celular. " * 6


@dataclass
class FakePreviewer:
    document: PreviewedDocument
    asked: list[str] = field(default_factory=list)

    def preview(self, name: str, mime: str, content: bytes) -> PreviewedDocument:
        self.asked.append(name)
        return self.document


@dataclass
class FakeVectors:
    texts_asked: list[str] = field(default_factory=list)

    def question(self, text: str, model: str | None = None, max_tokens: int | None = None) -> QuestionVector:
        return VECTOR

    def texts(self, texts: Sequence[str], model: str, max_tokens: int) -> TextVectors:
        self.texts_asked += texts
        return TextVectors(model, max_tokens, 2, VECTOR.index, VECTOR.experiment_index, [[1.0, 0.0] for _ in texts])

    def experiment(self, id: str) -> EmbeddingsExperiment | None:
        return None


@dataclass
class FakeRetriever:
    found: list[Source]
    searches: int = 0

    def search(
        self,
        index: str,
        vector: list[float],
        k: int,
        experiment: str | None = None,
        sha256s: Sequence[str] | None = None,
    ) -> list[Source]:
        self.searches += 1
        return self.found

    def courses(self, text: str, k: int) -> list[CourseMatch]:
        return []


@dataclass
class FakeOutlines:
    documents: list[DocumentOutline]

    def outlines(self) -> list[DocumentOutline]:
        return self.documents


def preview(*sections: tuple[list[str], str]) -> PreviewedDocument:
    return PreviewedDocument("x", 1, False, [PreviewSection(headings, text) for headings, text in sections])


def finder(document: PreviewedDocument, found: list[Source] | None = None) -> SimilarFinder:
    hit = Source("a:0", 0.8, "rutas metabólicas", ["Contenido"], [2], "a", "a.pdf", "000944", "BIOQUÍMICA")
    outlines = FakeOutlines(
        [DocumentOutline("a", "BIOQUÍMICA", None, "a.pdf", "000944", ["I. Objetivos", "Contenido"])]
    )
    return SimilarFinder(
        FakePreviewer(document), FakeVectors(), FakeRetriever([hit] if found is None else found), outlines
    )


def test_a_document_finds_the_corpus_documents_by_content_and_structure() -> None:
    document = preview((["OBJETIVOS"], PAGE), (["CONTENIDO"], PAGE))
    result = finder(document).find(SimilarRequest(Attachment("plan.pdf", "application/pdf", b"%PDF")))
    assert result.file.kind is AttachmentKind.DOCUMENT and result.file.headings == ["OBJETIVOS", "CONTENIDO"]
    assert [d.sha256 for d in result.documents] == ["a"]
    scores = result.documents[0].scores
    assert scores.content == pytest.approx(0.8) and scores.structure == 1.0
    assert result.documents[0].matches[0].text == "rutas metabólicas" and result.model == "modelo"


def test_a_picture_of_a_document_is_compared_too() -> None:
    result = finder(preview((["CONTENIDO"], PAGE))).find(SimilarRequest(Attachment("foto.jpg", "image/jpeg", b"jpg")))
    assert result.file.kind is AttachmentKind.IMAGE and result.documents


def test_a_picture_of_something_else_is_refused_before_searching() -> None:
    searching = finder(preview(([], "PARE")))
    with pytest.raises(InvalidQuestion, match="doesn't look like a document"):
        searching.find(SimilarRequest(Attachment("senal.png", "image/png", b"png")))
    assert isinstance(searching.retriever, FakeRetriever) and searching.retriever.searches == 0


def test_a_long_file_searches_with_a_sample_of_its_pieces() -> None:
    long = preview(*[([f"Tema {n}"], PAGE * 3) for n in range(40)])
    searching = finder(long)
    result = searching.find(SimilarRequest(Attachment("largo.docx", "", b"docx")))
    assert result.file.truncated is True
    assert isinstance(searching.retriever, FakeRetriever) and searching.retriever.searches == 24


@pytest.mark.parametrize("k", [0, 51])
def test_k_out_of_range_is_refused(k: int) -> None:
    with pytest.raises(InvalidQuestion, match="k goes"):
        finder(preview()).find(SimilarRequest(Attachment("plan.pdf", "", b"x"), k))


def test_an_empty_file_is_refused() -> None:
    with pytest.raises(InvalidQuestion, match="empty"):
        finder(preview()).find(SimilarRequest(Attachment("plan.pdf", "", b"")))
