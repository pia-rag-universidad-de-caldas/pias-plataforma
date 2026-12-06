"""POST /images/search and POST /images/ask on TestClient (feature 064): imagenes, data, embeddings and llm are
FakeModules behind an httpx.MockTransport."""

import base64
from collections.abc import Iterator

import pytest
from consultas_fakes import DESCRIPTION, FakeModules, hit, picture
from fastapi.testclient import TestClient

from consultas.api import ApiSettings, create_app

IMAGE = {"name": "foto.png", "content": base64.b64encode(b"\x89PNG foto").decode()}


@pytest.fixture
def fake() -> FakeModules:
    return FakeModules(hits=[hit("f1", 0.8)], pictures=[picture("p1", 0.9, sha256s=("a" * 64,))])


@pytest.fixture
def client(fake: FakeModules) -> Iterator[TestClient]:
    with TestClient(create_app(ApiSettings("http://server"), fake.modules())) as test_client:
        yield test_client


def test_a_text_finds_pictures_by_both_strategies(client: TestClient) -> None:
    direct = client.post("/images/search", json={"text": "mitocondria"})
    assert direct.status_code == 200
    found = direct.json()
    assert (found["query"], found["strategy"], found["model"], [h["id"] for h in found["images"]]) == (
        "text",
        "direct",
        "siglip",
        ["p1"],
    )
    assert set(found["images"][0]) >= {"id", "score", "name", "file", "description", "courses", "course_names"}
    bridge = client.post("/images/search", json={"text": "mitocondria", "strategy": "bridge", "k": 3}).json()
    assert ([h["id"] for h in bridge["images"]], [s["id"] for s in bridge["sources"]]) == (["p1"], ["f1"])


def test_an_image_finds_pictures_and_the_bridge_says_what_it_saw(client: TestClient) -> None:
    direct = client.post("/images/search", json={"image": IMAGE}).json()
    assert (direct["query"], [h["id"] for h in direct["images"]]) == ("image", ["p1"])
    bridge = client.post("/images/search", json={"image": IMAGE, "strategy": "bridge"}).json()
    assert bridge["description"] == DESCRIPTION


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"text": "a", "image": IMAGE},
        {"text": "a", "strategy": "otra"},
        {"text": "a", "k": 0},
        {"text": "a", "k": 51},
        {"text": "a", "otra": 1},
        {"image": {"name": "x.png", "content": "no es base64!"}},
        {"image": {"name": "plan.pdf", "content": "aGk="}},
    ],
)
def test_what_cannot_be_searched_is_422(client: TestClient, body: dict[str, object]) -> None:
    assert client.post("/images/search", json=body).status_code == 422


def test_an_image_is_asked_and_kept_in_its_chat(client: TestClient, fake: FakeModules) -> None:
    answer = client.post("/images/ask", json={"image": IMAGE})
    assert answer.status_code == 200
    found = answer.json()
    assert (found["strategy"], found["answer"], found["found"], [h["id"] for h in found["images"]]) == (
        "direct",
        fake.reply,
        True,
        ["p1"],
    )
    assert [s["id"] for s in found["sources"]] == ["f1"] and set(found["seconds"]) == {"search", "answer"}
    chat = client.get(f"/chats/{found['chat']}").json()
    assert len(chat["questions"]) == 1
    again = client.post("/images/ask", json={"image": IMAGE, "question": "¿y?", "chat": found["chat"]}).json()
    assert again["chat"] == found["chat"]


def test_by_the_bridge_the_image_is_an_attachment(client: TestClient) -> None:
    found = client.post("/images/ask", json={"image": IMAGE, "strategy": "bridge"}).json()
    assert (found["description"], [a["name"] for a in found["attachments"]]) == (DESCRIPTION, ["foto.png"])


def test_imagenes_down_is_503_saying_which(client: TestClient, fake: FakeModules) -> None:
    fake.down = {"imagenes"}
    answer = client.post("/images/search", json={"text": "a"})
    assert answer.status_code == 503 and answer.json()["detail"].startswith("imagenes is not answering")
    assert client.post("/images/search", json={"text": "a", "strategy": "bridge"}).status_code == 200
