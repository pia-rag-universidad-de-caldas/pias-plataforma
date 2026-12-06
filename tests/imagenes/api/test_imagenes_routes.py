"""The imagenes API on TestClient (feature 064): data is a dict behind an httpx.MockTransport, the model and the folder
fakes."""

import base64
import hashlib
import time
from collections.abc import Iterator
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient
from imagenes_fakes import PICTURE, FakeEncoder, FakeFolders, FakeImagenesData, course_row

from common.http import Json
from imagenes.adapters import HttpSession
from imagenes.api import ApiSettings, create_app
from imagenes.config import DIMENSIONS, README

KREBS = PICTURE + b" krebs"
INDEX = "vec_imagen_siglip2_base_patch16_224_768"


@dataclass(frozen=True)
class FakeSettings(ApiSettings):
    data: FakeImagenesData | None = None

    def session(self) -> HttpSession:
        assert self.data is not None
        return self.data.session()


@pytest.fixture
def data() -> FakeImagenesData:
    return FakeImagenesData(
        [
            course_row("BIOQUÍMICA", "P1", "a" * 64, "0200711"),
            course_row("BIOQUIMICA", "P2", "b" * 64, "0200730"),
            course_row("FÍSICA", "P3", "c" * 64),
        ]
    )


@pytest.fixture
def folders() -> FakeFolders:
    return FakeFolders({"BIOQUIMICA/krebs.png": KREBS})


@pytest.fixture
def encoder() -> FakeEncoder:
    return FakeEncoder()


@pytest.fixture
def client(data: FakeImagenesData, folders: FakeFolders, encoder: FakeEncoder) -> Iterator[TestClient]:
    settings = FakeSettings("http://127.0.0.1:9", data=data)  # nothing listens there: /health says data is down
    with TestClient(create_app(settings, encoder, folders)) as test_client:
        yield test_client


def wait(client: TestClient, path: str) -> Json:
    for _ in range(300):
        found = client.get(path).json()
        if found["status"] in ("finished", "failed", "cancelled"):
            return found
        time.sleep(0.01)
    raise AssertionError(f"{path} didn't end")


def test_folders_are_made_for_the_courses_data_knows(client: TestClient, folders: FakeFolders) -> None:
    made = client.post("/folders", json={})
    assert made.status_code == 201
    assert (made.json()["created"], made.json()["existing"], made.json()["readme"]) == (
        ["FISICA"],
        ["BIOQUIMICA"],
        README,
    )
    assert folders.readme is not None and "imagenes" in folders.readme[1].lower()
    listed = {f["name"]: (f["images"], f["known"]) for f in client.get("/folders").json()}
    assert listed == {"BIOQUIMICA": (1, True), "FISICA": (0, True)}


def test_folders_of_some_courses_and_those_data_does_not_know(client: TestClient) -> None:
    found = client.post("/folders", json={"courses": ["física", "Química"]}).json()
    assert (found["created"], found["unknown"]) == (["FISICA"], ["Química"])
    assert client.post("/folders", json={"limit": 0}).status_code == 422


def test_a_run_embeds_the_folders_and_serves_each_picture(client: TestClient, data: FakeImagenesData) -> None:
    started = client.post("/runs", json={})
    assert started.status_code == 202
    run = wait(client, f"/runs/{started.json()['id']}")
    assert (run["status"], run["progress"]["embedded"], run["courses"]) == ("finished", 1, ["BIOQUIMICA"])
    sha = hashlib.sha256(KREBS).hexdigest()
    assert ("IMAGEN", sha) in data.nodes and INDEX in data.indexes
    served = client.get(f"/images/{sha}/file")
    assert (served.status_code, served.content, served.headers["content-type"]) == (200, KREBS, "image/png")
    assert client.get("/images/nada/file").status_code == 404
    assert any(r["id"] == run["id"] for r in client.get("/runs").json())


def test_simulate_says_what_it_would_do_without_writing(client: TestClient, data: FakeImagenesData) -> None:
    found = client.post("/runs", json={"simulate": True})
    assert found.status_code == 200
    body = found.json()
    assert (body["id"], body["progress"]["embedded"], data.batches) == ("simulation", 1, [])


def test_without_the_model_a_run_and_the_vectors_are_503(client: TestClient, encoder: FakeEncoder) -> None:
    encoder.installed = False
    assert client.post("/runs", json={}).status_code == 503
    assert client.post("/vectors", json={"texts": ["a"]}).status_code == 503
    assert client.post("/runs", json={"simulate": True}).status_code == 200  # it calculates nothing


def test_texts_and_pictures_become_vectors_of_the_same_space(client: TestClient) -> None:
    texts = client.post("/vectors", json={"texts": ["ciclo de krebs", "célula"]}).json()
    assert (texts["model"], texts["dimensions"], texts["index"], len(texts["vectors"])) == (
        "google/siglip2-base-patch16-224",
        DIMENSIONS,
        INDEX,
        2,
    )
    pictures = client.post("/vectors", json={"images": [base64.b64encode(KREBS).decode()]}).json()
    assert len(pictures["vectors"][0]) == DIMENSIONS


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"texts": ["a"], "images": ["aGk="]},
        {"images": ["no es base64!"]},
        {"images": [base64.b64encode(b"no es una imagen").decode()]},
        {"texts": []},
        {"texts": ["a"], "otra": 1},
    ],
)
def test_what_is_not_texts_or_pictures_is_422(client: TestClient, body: dict[str, object]) -> None:
    assert client.post("/vectors", json=body).status_code == 422


def test_health_and_config_say_the_model_the_folder_and_the_index(client: TestClient) -> None:
    health = client.get("/health").json()
    assert (health["status"], health["model"], health["cached"], health["data"], health["folder"]) == (
        "degraded",
        "installed",
        True,
        "unavailable",
        "/fake/imagenes",
    )
    config = client.get("/config").json()
    assert (config["index"], config["dimensions"], ".png" in config["types"]) == (INDEX, DIMENSIONS, True)


def test_data_down_is_503(client: TestClient, data: FakeImagenesData) -> None:
    data.down = True
    assert client.get("/folders").status_code == 503
    assert client.post("/folders", json={}).status_code == 503
