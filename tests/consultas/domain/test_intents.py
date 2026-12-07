import pytest

from consultas.domain import mentions_document, named_documents, same_structure, shows_only, sparse_lines, wants_similar
from consultas.models import DocumentOutline


def _doc(sha: str, origin: str, code: str = "011111") -> DocumentOutline:
    return DocumentOutline(sha * 64, None, None, origin, code, [])


@pytest.mark.parametrize(
    ("question", "lines"),
    [
        ("dame todos los documentos que solo tengan titulos y un par o menos de renglones", 2),
        ("documentos con 3 líneas o menos bajo cada título", 3),
        ("documentos que solo tengan títulos", 0),
        ("documentos con ningún renglón", 0),
        ("los PIAA con pocos renglones", 2),
        ("¿qué evalúa el curso de ética?", None),
        ("renglones del curso de ética", None),
    ],
)
def test_sparse_lines_reads_how_much_text_a_list_allows(question: str, lines: int | None) -> None:
    assert sparse_lines(question) == lines


def test_same_structure_and_similar_are_asked_in_words() -> None:
    assert same_structure("dame los que tengan la misma estructura")
    assert not same_structure("¿cuál es la estructura del curso?")
    assert wants_similar("¿hay documentos parecidos a este?")
    assert not wants_similar("¿qué evalúa?")


def test_a_piaa_code_names_every_version_of_it_the_newest_first() -> None:
    corpus = [_doc("a", "2020/a.pdf", "014352"), _doc("b", "2025/b.pdf", "014352"), _doc("c", "2025/c.pdf")]
    assert [d.sha256[0] for d in named_documents("muéstrame el PIAA 014352", corpus)] == ["b", "a"]


def test_a_course_code_names_the_files_that_carry_it() -> None:
    corpus = [_doc("a", "2025/x/2025-01-24-07.58.25.000000_G5H0167_Teoria.docx"), _doc("b", "2025/x/G4H0072-1.pdf")]
    assert [d.sha256[0] for d in named_documents("ver el G5H0167", corpus)] == ["a"]


def test_words_of_a_file_name_name_it_only_when_the_question_speaks_of_a_document() -> None:
    corpus = [
        _doc("a", "2022/x/2022-02-04-13.44.40.000000_Etica_Profesional_para_cargar.doc"),
        _doc("b", "y/Viola.pdf"),
    ]
    assert [d.sha256[0] for d in named_documents("muéstrame el documento de ética profesional", corpus)] == ["a"]
    assert named_documents("¿qué es la ética profesional?", corpus) == []
    assert not mentions_document("¿qué es la ética profesional?")
    assert mentions_document("abre el PIAA 014352")


CORPUS = [
    _doc("r", "2026/06_Junio/Semana_02/672327/2026-06-13-08.25.14.000000_9924G8F-BasesDatosRelacionales-v2.pdf"),
    _doc("i", "2025/02/019699/2025-02-26-10.42.00.000000_57G8F_-_Bases_de_Datos_I.docx.pdf"),
    _doc("f", "2024/04/021183/2024-04-18-10.17.22.000000_FOLCLOR-RA.docx"),
]


@pytest.mark.parametrize(
    "question",
    [
        "dame el pia de base de datos relacionales",
        "¿cuál es el PIA de bases de datos relacionales?",
        "de que trata el pia de bases de datos relacionales",
    ],
)
def test_a_file_name_written_together_names_its_document(question: str) -> None:
    assert [d.sha256[0] for d in named_documents(question, CORPUS)] == ["r"]


def test_a_document_without_file_words_is_named_by_its_course() -> None:
    corpus = [DocumentOutline("c" * 64, "Ética profesional", None, "2020/x/G4H0072-1.pdf", "012337", [])]
    assert [d.code for d in named_documents("dame el pia de ética profesional", corpus)] == ["012337"]


@pytest.mark.parametrize(
    ("question", "only"),
    [
        ("dame el pia de bases de datos", True),
        ("¿Cuál es el PIA de ética?", True),
        ("muéstrame el documento", True),
        ("dame la bibliografía de bases de datos", False),
        ("de que trata el pia de ética", False),
    ],
)
def test_only_a_request_to_see_a_document_skips_the_llm(question: str, only: bool) -> None:
    assert shows_only(question) is only
