"""The names of the courses and pictures, the courses grouped by name and the folders to make (feature 064)."""

import pytest

from imagenes.domain import chosen, courses, described, fold, folders, image_index, mime, vector_property
from imagenes.models import Course, CourseRow, FoldersRequest


@pytest.mark.parametrize(
    ("name", "folded"),
    [
        ("BIOQUÍMICA", "BIOQUIMICA"),
        ("Álgebra lineal", "ALGEBRA_LINEAL"),
        ("SEMINARIO: HEGEL", "SEMINARIO_HEGEL"),
        ("  física   ii ", "FISICA_II"),
        ("¿?", ""),
    ],
)
def test_a_course_is_its_name_folded(name: str, folded: str) -> None:
    assert fold(name) == folded


def test_a_picture_without_text_is_described_by_its_name() -> None:
    assert described("ciclo_de_krebs.png") == "ciclo de krebs"
    assert described("mapa-mental.final.jpg") == "mapa mental final"
    assert described("x.png", "  Diagrama   del ciclo\n") == "Diagrama del ciclo"


def test_only_the_types_of_picture_have_a_mime() -> None:
    assert (mime("a.PNG"), mime("b.jpeg"), mime("c.webp"), mime("d.pdf"), mime("sin")) == (
        "image/png",
        "image/jpeg",
        "image/webp",
        None,
        None,
    )


def test_the_index_and_property_carry_the_model_and_its_dimensions() -> None:
    index = image_index()
    assert vector_property() == "embedding_siglip2_base_patch16_224_768"
    assert (index.name, index.label, index.property, index.dimensions) == (
        "vec_imagen_siglip2_base_patch16_224_768",
        "IMAGEN",
        vector_property(),
        768,
    )


ROWS = [
    CourseRow("BIOQUÍMICA", "0200711", "P1", "a" * 64),
    CourseRow("BIOQUIMICA", "0200730", "P2", "b" * 64),
    CourseRow("BIOQUÍMICA", "0240213", "P3", "c" * 64),
    CourseRow("Álgebra lineal", None, "P4", "d" * 64),
    CourseRow("¿?", None, "P5", "e" * 64),  # no letter nor digit: no course
]


def test_the_courses_are_grouped_by_their_folded_name() -> None:
    found = courses(ROWS)
    assert [c.id for c in found] == ["ALGEBRA_LINEAL", "BIOQUIMICA"]
    bio = found[1]
    assert (bio.name, bio.codes, bio.piaa, bio.documents, bio.folder) == (
        "BIOQUÍMICA",
        ("0200711", "0200730", "0240213"),
        ("P1", "P2", "P3"),
        3,
        "BIOQUIMICA",
    )


def test_on_a_tie_the_name_with_accents_wins() -> None:
    found = courses([CourseRow("FISICA", None, "P1", "a" * 64), CourseRow("FÍSICA", None, "P2", "b" * 64)])
    assert found[0].name == "FÍSICA"


def test_without_courses_every_one_is_chosen_those_with_most_documents_first() -> None:
    known = courses(ROWS)
    found, unknown = chosen(known, FoldersRequest())
    assert ([c.id for c in found], unknown) == (["BIOQUIMICA", "ALGEBRA_LINEAL"], [])
    assert [c.id for c in chosen(known, FoldersRequest(limit=1))[0]] == ["BIOQUIMICA"]


def test_the_courses_asked_for_are_found_by_name_or_id_and_the_rest_are_unknown() -> None:
    known = courses(ROWS)
    found, unknown = chosen(known, FoldersRequest(("álgebra lineal", "BIOQUIMICA", "Química")))
    assert ([c.id for c in found], unknown) == (["ALGEBRA_LINEAL", "BIOQUIMICA"], ["Química"])


def test_each_folder_says_its_course_and_whether_data_knows_it() -> None:
    known = [Course("BIOQUIMICA", "BIOQUÍMICA")]
    found = folders({"Bioquímica": 2, "OTRA": 0}, known)
    assert [(f.name, f.course, f.images, f.known) for f in found] == [
        ("Bioquímica", "BIOQUIMICA", 2, True),
        ("OTRA", "OTRA", 0, False),
    ]
