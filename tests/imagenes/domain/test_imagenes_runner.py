"""A run synchronizes the folders with data (feature 064): what is new is embedded, what didn't change is skipped, what
left the folders is removed; a bad picture fails alone and only the outside stops it."""

import base64
import hashlib

import pytest
from imagenes_fakes import PICTURE, FakeEncoder, FakeFolders, FakeImagenesData, course_row

from imagenes.config import EMBEDDING_BATCH, MAX_IMAGE_BYTES, MODEL
from imagenes.domain import ImageRunner, RunEvents, course_batch, fingerprint, image_batch, plan, vector_property
from imagenes.models import (
    Course,
    ImageFailure,
    ImageFile,
    PlannedImage,
    RunProgress,
    RunRequest,
    StoredImage,
    UpstreamDown,
)

A, B = "a" * 64, "b" * 64
KREBS = PICTURE + b" krebs"
CELL = PICTURE + b" cell"


def sha(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def file(path: str, content: bytes = KREBS, description: str | None = None, size: int | None = None) -> ImageFile:
    folder, name = path.split("/", 1)
    return ImageFile(folder, name, path, len(content) if size is None else size, sha(content), description)


# the plan


def test_a_new_picture_is_embedded_with_its_course_and_description() -> None:
    found = plan([file("BIOQUIMICA/ciclo_de_krebs.png")], [], [Course("BIOQUIMICA", "BIOQUÍMICA")], MODEL)
    [image] = found.embed
    assert (image.id, image.name, image.mime, image.courses, image.description, image.replaces) == (
        sha(KREBS),
        "ciclo_de_krebs.png",
        "image/png",
        ("BIOQUIMICA",),
        "ciclo de krebs",
        False,
    )
    assert ([c.id for c in found.courses], found.unknown, found.total) == (["BIOQUIMICA"], (), 1)


def test_the_same_picture_in_two_folders_is_one_that_illustrates_both() -> None:
    files = [file("BIOQUIMICA/krebs.png"), file("FISIOLOGIA/krebs.png", description="Ciclo de Krebs")]
    [image] = plan(files, [], [], MODEL).embed
    assert (image.courses, image.paths, image.description) == (
        ("BIOQUIMICA", "FISIOLOGIA"),
        ("BIOQUIMICA/krebs.png", "FISIOLOGIA/krebs.png"),
        "krebs; Ciclo de Krebs",
    )


def test_what_did_not_change_is_skipped_and_what_changed_replaces_itself() -> None:
    files = [file("BIOQUIMICA/krebs.png")]
    same = fingerprint(sha(KREBS), MODEL, ("BIOQUIMICA",), "krebs")
    assert plan(files, [StoredImage(sha(KREBS), same)], [], MODEL).unchanged == (sha(KREBS),)
    [moved] = plan(files, [StoredImage(sha(KREBS), "other")], [], MODEL).embed
    assert moved.replaces
    [forced] = plan(files, [StoredImage(sha(KREBS), same)], [], MODEL, force=True).embed
    assert forced.replaces


def test_what_left_the_folders_is_removed() -> None:
    assert plan([], [StoredImage("gone", "x")], [], MODEL).remove == ("gone",)


def test_a_folder_data_does_not_know_is_still_a_course_but_unknown() -> None:
    found = plan([file("Mi Materia/x.png")], [], [], MODEL)
    assert ([c.id for c in found.courses], [c.folder for c in found.courses], found.unknown) == (
        ["MI_MATERIA"],
        ["Mi Materia"],
        ("Mi Materia",),
    )


@pytest.mark.parametrize(
    ("picture", "reason"),
    [
        (file("BIOQUIMICA/notas.pdf"), "type"),
        (file("¿?/x.png"), "course"),
        (ImageFile("BIOQUIMICA", "x.png", "BIOQUIMICA/x.png", 3, "", None), "read"),
        (file("BIOQUIMICA/vacia.png", b"", size=0), "empty"),
        (file("BIOQUIMICA/grande.png", size=MAX_IMAGE_BYTES + 1), "MiB"),
    ],
)
def test_a_picture_that_cannot_be_embedded_is_rejected_alone(picture: ImageFile, reason: str) -> None:
    found = plan([picture, file("BIOQUIMICA/ok.png", CELL)], [], [], MODEL)
    assert [f.path for f in found.rejected] == [picture.path] and reason in found.rejected[0].error
    assert [i.path for i in found.embed] == ["BIOQUIMICA/ok.png"]


# the batches


def test_the_courses_are_merged_and_linked_to_their_piaa() -> None:
    batch = course_batch([Course("BIOQUIMICA", "BIOQUÍMICA", ("0200711",), ("P1", "P2"), 2)])
    [node] = batch.nodes
    assert (node.key.label, node.key.id, node.mode.value, node.properties["nombre"]) == (
        "ASIGNATURA",
        "BIOQUIMICA",
        "merge",
        "BIOQUÍMICA",
    )
    assert [(link.type.value, link.target.id) for link in batch.links] == [("PERTENECE", "P1"), ("PERTENECE", "P2")]


def test_a_picture_is_written_whole_with_its_vector_in_the_index_property() -> None:
    image = PlannedImage("id", "k.png", "BIO/k.png", "image/png", 3, "krebs", ("BIO",), "f", ("BIO/k.png",))
    batch = image_batch(image, b"abc", [0.5, 0.5], MODEL, vector_property())
    [node] = batch.nodes
    assert (node.mode.value, node.properties["contenido"], node.properties[vector_property()]) == (
        "replace",
        base64.b64encode(b"abc").decode(),
        [0.5, 0.5],
    )
    assert node.properties["huella_imagen"] == "f" and node.properties["asignaturas"] == ["BIO"]
    assert [(link.type.value, link.target.label.value, link.target.id) for link in batch.links] == [
        ("ILUSTRA", "ASIGNATURA", "BIO")
    ]


# the run


def run(
    folders: FakeFolders, data: FakeImagenesData, encoder: FakeEncoder | None = None, **request: bool
) -> tuple[RunProgress, list[ImageFailure]]:
    failures: list[ImageFailure] = []
    with data.session() as session:
        progress = ImageRunner.run(
            folders,
            session.images,
            session.courses,
            encoder or FakeEncoder(),
            RunRequest(**request),
            RunEvents(failure=failures.append),
        )
    return progress, failures


@pytest.fixture
def data() -> FakeImagenesData:
    return FakeImagenesData([course_row("BIOQUÍMICA", "P1", A, "0200711"), course_row("BIOQUIMICA", "P2", B)])


def test_a_run_writes_the_courses_the_pictures_and_the_index(data: FakeImagenesData) -> None:
    folders = FakeFolders({"BIOQUIMICA/krebs.png": KREBS, "BIOQUIMICA/celula.png": CELL})
    progress, failures = run(folders, data)
    assert (progress.embedded, progress.errors, failures) == (2, 0, [])
    assert set(data.indexes) == {"vec_imagen_siglip2_base_patch16_224_768"}
    stored = data.nodes[("IMAGEN", sha(KREBS))]
    embedded = stored[vector_property()]
    assert isinstance(embedded, list) and len(embedded) == 768
    assert (stored["nombre"], stored["asignaturas"]) == ("krebs.png", ["BIOQUIMICA"])
    assert ("ILUSTRA", "IMAGEN", sha(KREBS), "ASIGNATURA", "BIOQUIMICA") in data.links
    belongs = {("PERTENECE", "ASIGNATURA", "BIOQUIMICA", "PIAA", piaa) for piaa in ("P1", "P2")}
    assert belongs <= data.links
    assert data.nodes[("ASIGNATURA", "BIOQUIMICA")]["codigos"] == ["0200711"]


def test_a_second_run_without_changes_embeds_nothing_and_removing_one_deletes_it(data: FakeImagenesData) -> None:
    folders = FakeFolders({"BIOQUIMICA/krebs.png": KREBS, "BIOQUIMICA/celula.png": CELL})
    run(folders, data)
    encoder = FakeEncoder()
    again, _ = run(folders, data, encoder)
    assert (again.embedded, again.unchanged, encoder.batches) == (0, 2, [])
    del folders.files["BIOQUIMICA/celula.png"]
    after, _ = run(folders, data)
    assert (after.removed, ("IMAGEN", sha(CELL)) in data.nodes) == (1, False)


def test_moving_a_picture_to_another_folder_moves_its_course(data: FakeImagenesData) -> None:
    folders = FakeFolders({"BIOQUIMICA/krebs.png": KREBS})
    run(folders, data)
    folders.files = {"FISIOLOGIA/krebs.png": KREBS}
    progress, _ = run(folders, data)
    assert progress.embedded == 1
    links = {link for link in data.links if link[0] == "ILUSTRA"}
    assert links == {("ILUSTRA", "IMAGEN", sha(KREBS), "ASIGNATURA", "FISIOLOGIA")}


def test_a_picture_the_model_cannot_read_fails_alone(data: FakeImagenesData) -> None:
    folders = FakeFolders({"BIOQUIMICA/krebs.png": KREBS, "BIOQUIMICA/rota.png": b"not a picture"})
    progress, failures = run(folders, data)
    assert (progress.embedded, progress.errors) == (1, 1)
    assert [f.path for f in failures] == ["BIOQUIMICA/rota.png"]


def test_a_picture_the_disk_cannot_give_fails_alone(data: FakeImagenesData) -> None:
    folders = FakeFolders({"BIOQUIMICA/krebs.png": KREBS, "BIOQUIMICA/celula.png": CELL})
    folders.unreadable = {"BIOQUIMICA/celula.png"}
    progress, failures = run(folders, data)
    assert (progress.embedded, progress.errors, [f.path for f in failures]) == (1, 1, ["BIOQUIMICA/celula.png"])


def test_simulate_only_counts(data: FakeImagenesData) -> None:
    progress, _ = run(FakeFolders({"BIOQUIMICA/krebs.png": KREBS}), data, simulate=True)
    assert (progress.embedded, data.batches, data.indexes) == (1, [], {})


def test_without_the_model_or_with_data_down_the_run_stops(data: FakeImagenesData) -> None:
    folders = FakeFolders({"BIOQUIMICA/krebs.png": KREBS})
    with pytest.raises(UpstreamDown):
        run(folders, data, FakeEncoder(installed=False))
    data.down = True
    with pytest.raises(UpstreamDown):
        run(folders, data)


def test_a_model_of_other_dimensions_stops_the_run(data: FakeImagenesData) -> None:
    with pytest.raises(UpstreamDown, match="768"):
        run(FakeFolders({"BIOQUIMICA/krebs.png": KREBS}), data, FakeEncoder(dimensions=3))


def test_the_pictures_are_embedded_in_batches_and_stop_is_asked_before_each(data: FakeImagenesData) -> None:
    files = {f"BIOQUIMICA/{i}.png": PICTURE + bytes([i]) for i in range(EMBEDDING_BATCH + 1)}
    encoder = FakeEncoder()
    asked: list[int] = []

    def stop() -> bool:
        asked.append(1)
        return len(asked) > 1  # the second batch is not done

    with data.session() as session:
        progress = ImageRunner.run(
            FakeFolders(files), session.images, session.courses, encoder, RunRequest(), RunEvents(stop=stop)
        )
    assert (encoder.batches, progress.embedded) == ([EMBEDDING_BATCH], EMBEDDING_BATCH)
