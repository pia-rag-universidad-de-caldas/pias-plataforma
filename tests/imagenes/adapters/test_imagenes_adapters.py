"""The disk (LocalFolders) and data over HTTP (DataClient, the stores) of imagenes (feature 064)."""

import hashlib
from pathlib import Path

import httpx
import pytest
from imagenes_fakes import PICTURE, FakeImagenesData, course_row

from imagenes.adapters import HttpSession, LocalFolders
from imagenes.domain import image_index
from imagenes.models import CourseRow, ImageError, UpstreamDown


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "BIOQUIMICA").mkdir()
    (tmp_path / "BIOQUIMICA" / "krebs.png").write_bytes(PICTURE)
    (tmp_path / "BIOQUIMICA" / "krebs.txt").write_text("Ciclo de Krebs", encoding="utf-8")
    (tmp_path / "BIOQUIMICA" / "notas.docx").write_bytes(b"no")
    (tmp_path / "BIOQUIMICA" / ".oculta.png").write_bytes(PICTURE)
    (tmp_path / "VACIA").mkdir()
    (tmp_path / "LEEME.txt").write_text("guía", encoding="utf-8")
    return tmp_path


def test_the_pictures_are_those_of_a_known_type_in_each_course_folder(root: Path) -> None:
    disk = LocalFolders(str(root))
    [picture] = disk.images()
    assert (picture.folder, picture.name, picture.path, picture.size, picture.description) == (
        "BIOQUIMICA",
        "krebs.png",
        "BIOQUIMICA/krebs.png",
        len(PICTURE),
        "Ciclo de Krebs",
    )
    assert picture.sha256 == hashlib.sha256(PICTURE).hexdigest()
    assert disk.counts() == {"BIOQUIMICA": 1, "VACIA": 0}


def test_a_picture_is_read_only_inside_the_folder(root: Path) -> None:
    disk = LocalFolders(str(root))
    assert disk.read("BIOQUIMICA/krebs.png") == PICTURE
    with pytest.raises(ImageError, match="outside"):
        disk.read("../fuera.png")
    with pytest.raises(ImageError):
        disk.read("BIOQUIMICA/no_esta.png")


def test_create_makes_the_missing_folders_and_the_readme_once(tmp_path: Path) -> None:
    disk = LocalFolders(str(tmp_path / "imagenes"))
    assert not disk.exists()
    assert disk.create(["BIOQUIMICA", "FISICA"], "LEEME.txt", "instrucciones") == (["BIOQUIMICA", "FISICA"], [])
    (tmp_path / "imagenes" / "LEEME.txt").write_text("editado", encoding="utf-8")
    assert disk.create(["FISICA", "QUIMICA"], "LEEME.txt", "otra") == (["QUIMICA"], ["FISICA"])
    assert (tmp_path / "imagenes" / "LEEME.txt").read_text(encoding="utf-8") == "editado"


def test_a_folder_that_does_not_exist_has_no_pictures(tmp_path: Path) -> None:
    disk = LocalFolders(str(tmp_path / "nada"))
    assert (disk.exists(), disk.images(), disk.counts()) == (False, [], {})


def test_the_courses_of_data_are_read_and_a_row_without_its_piaa_is_skipped() -> None:
    data = FakeImagenesData([course_row("BIOQUÍMICA", "P1", "a" * 64, "0200711")])
    data.rows.append({"name": "SIN PIAA", "sha256": "b" * 64})
    with data.session() as session:
        assert session.courses.courses() == [CourseRow("BIOQUÍMICA", "0200711", "P1", "a" * 64)]


def test_a_data_without_the_courses_route_is_down() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "Not Found"})

    with (
        HttpSession("http://server", transport=httpx.MockTransport(handler)) as session,
        pytest.raises(UpstreamDown, match="feature 064"),
    ):
        session.courses.courses()


def test_an_index_with_that_name_and_another_definition_stops_the_machine() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(409, json={"detail": "another definition"})

    with (
        HttpSession("http://server", transport=httpx.MockTransport(handler)) as session,
        pytest.raises(UpstreamDown, match="409"),
    ):
        session.images.ensure_index(image_index())


def test_the_stored_pictures_are_listed_without_their_content_and_read_with_it() -> None:
    data = FakeImagenesData()
    data.nodes[("IMAGEN", "x")] = {"huella_imagen": "f", "mime": "image/png", "contenido": "aGk=", "embedding_m": [1]}
    with data.session() as session:
        [stored] = session.images.stored()
        assert (stored.id, stored.fingerprint) == ("x", "f")
        assert session.images.content("x") == ("image/png", b"hi")
        assert session.images.content("nada") is None
        assert session.images.delete("x") and not session.images.delete("x")


def test_the_runs_are_kept_as_their_json() -> None:
    data = FakeImagenesData()
    with data.session() as session:
        session.runs.save("r1", "finished", "2026-12-05T10:00:00", '{"id": "r1"}')
        assert (session.runs.details(), session.runs.detail("r1"), session.runs.detail("r2")) == (
            ['{"id": "r1"}'],
            '{"id": "r1"}',
            None,
        )
