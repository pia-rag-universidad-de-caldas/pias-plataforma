"""The rules of similar documents (feature 065): file kinds, the document check, titles and the two scores."""

import pytest

from consultas.domain import (
    check_document,
    content_scores,
    file_kind,
    guessed_titles,
    normalized,
    outline,
    ranked,
    shared,
    structure,
)
from consultas.models import (
    Attachment,
    AttachmentKind,
    DocumentOutline,
    InvalidQuestion,
    SimilarOrder,
    Source,
)


def source(id: str, sha256: str, score: float) -> Source:
    return Source(id, score, f"texto {id}", ["Objetivos"], [1], sha256, f"{sha256}.pdf", "000944", "BIOQUÍMICA")


def document(sha256: str, *headings: str) -> DocumentOutline:
    return DocumentOutline(sha256, f"curso {sha256}", None, f"{sha256}.pdf", "000944", list(headings))


@pytest.mark.parametrize(
    ("name", "mime", "kind"),
    [
        ("plan.pdf", "", AttachmentKind.DOCUMENT),
        ("plan", "application/msword", AttachmentKind.DOCUMENT),
        ("foto.JPG", "application/octet-stream", AttachmentKind.IMAGE),
        ("escaneo", "image/tiff", AttachmentKind.IMAGE),
    ],
)
def test_the_kind_comes_from_the_mime_or_the_extension(name: str, mime: str, kind: AttachmentKind) -> None:
    assert file_kind(Attachment(name, mime, b"x")) is kind


def test_another_kind_of_file_is_refused() -> None:
    with pytest.raises(InvalidQuestion, match="can't be compared"):
        file_kind(Attachment("cancion.mp3", "audio/mpeg", b"x"))


def test_a_picture_with_little_text_is_not_a_document() -> None:
    with pytest.raises(InvalidQuestion, match="doesn't look like a document"):
        check_document(AttachmentKind.IMAGE, "gato.jpg", 12)


def test_a_document_without_text_is_refused() -> None:
    with pytest.raises(InvalidQuestion, match="no text"):
        check_document(AttachmentKind.DOCUMENT, "vacio.pdf", 0)


def test_a_picture_with_a_page_of_text_is_a_document() -> None:
    check_document(AttachmentKind.IMAGE, "plan.jpg", 900)


@pytest.mark.parametrize(
    ("title", "plain"),
    [
        ("I. OBJETIVOS", "objetivos"),
        ("3.2. Metodología:", "metodologia"),
        ("a) Evaluación del curso", "evaluacion del curso"),
        ("IV) Bibliografía", "bibliografia"),
        ("Introducción", "introduccion"),
    ],
)
def test_a_title_is_compared_without_numbering_accents_nor_case(title: str, plain: str) -> None:
    assert normalized(title) == plain


def test_an_outline_drops_empty_titles_and_repeated_neighbours() -> None:
    assert outline(["I. Objetivos", "OBJETIVOS", "", "II. Metodología"]) == ["objetivos", "metodologia"]


def test_the_same_outline_is_fully_similar_and_a_different_one_is_not() -> None:
    mine = ["objetivos", "metodologia", "evaluacion"]
    assert structure(mine, mine) == 1.0
    assert structure(mine, ["historia", "anexos"]) == 0.0
    assert structure(mine, []) == 0.0


def test_shared_titles_keep_the_files_order() -> None:
    assert shared(["objetivos", "contenido", "evaluacion"], ["objetivos", "anexos", "evaluacion"]) == [
        "objetivos",
        "evaluacion",
    ]


def test_content_rewards_a_document_close_to_every_piece() -> None:
    searches = [[source("a1", "a", 0.9), source("b1", "b", 0.95)], [source("a2", "a", 0.8)]]
    scores, chunks = content_scores(searches)
    assert scores == pytest.approx({"a": 0.85, "b": 0.475})
    assert [c.id for c in chunks["a"]] == ["a1", "a2"]


def test_ranking_combines_content_and_structure_and_can_order_by_either() -> None:
    outlines = [document("a", "Objetivos", "Contenido"), document("b", "Objetivos", "Metodología")]
    searches = [[source("a1", "a", 0.9), source("b1", "b", 0.5)]]
    mine = ["objetivos", "metodologia"]
    combined = ranked(mine, outlines, searches, 10)
    assert [d.sha256 for d in combined] == ["a", "b"]
    assert combined[1].scores.structure == 1.0 and combined[1].shared_headings == ["objetivos", "metodologia"]
    by_structure = ranked(mine, outlines, searches, 10, SimilarOrder.STRUCTURE)
    assert [d.sha256 for d in by_structure] == ["b", "a"]


def test_a_document_with_nothing_in_common_is_left_out_and_k_cuts() -> None:
    outlines = [document("a", "Objetivos"), document("b", "Anexos"), document("c", "Objetivos")]
    assert [d.sha256 for d in ranked(["objetivos"], outlines, [], 1)] == ["a"]
    assert [d.sha256 for d in ranked(["objetivos"], outlines, [], 10)] == ["a", "c"]


def test_titles_are_guessed_from_a_text_without_them() -> None:
    text = (
        "OBJETIVOS\nComprender el ciclo de Krebs. II. CONTENIDO PROGRAMATICO Enzimas y glucolisis. "
        "III. METODOLOGÍA Clases.\nUna línea normal."
    )
    assert guessed_titles(text) == ["OBJETIVOS", "CONTENIDO PROGRAMATICO", "METODOLOGÍA"]
