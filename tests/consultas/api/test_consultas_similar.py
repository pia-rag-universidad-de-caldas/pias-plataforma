"""POST /similar (feature 065) on TestClient: parsing, embeddings and data are FakeModules."""

import base64
from collections.abc import Iterator

import pytest
from consultas_fakes import FakeModules, hit
from fastapi.testclient import TestClient

from consultas.api import ApiSettings, create_app

PAGE = "El curso estudia las rutas metabólicas, las enzimas y la bioenergética celular. " * 4


def file(name: str, content: bytes = b"%PDF", mime: str | None = None) -> dict[str, object]:
    body: dict[str, object] = {"name": name, "content": base64.b64encode(content).decode()}
    return body if mime is None else {**body, "mime": mime}


@pytest.fixture
def fake() -> FakeModules:
    found = FakeModules(hits=[hit("f1", 0.8)])
    found.preview = {
        "name": "plan.pdf",
        "pages": 1,
        "truncated": False,
        "text": PAGE,
        "sections": [{"headings": ["Evaluación"], "text": PAGE, "pages": [1]}],
    }
    found.outlines = [
        {
            "sha256": "a" * 64,
            "name": "BIOQUÍMICA",
            "activity_code": None,
            "origin": "x.pdf",
            "code": "020055",
            "headings": ["III. EVALUACIÓN"],
        },
        {"sha256": "b" * 64, "name": "OTRO", "activity_code": None, "origin": "y.pdf", "code": "1", "headings": []},
    ]
    return found


@pytest.fixture
def client(fake: FakeModules) -> Iterator[TestClient]:
    with TestClient(create_app(ApiSettings("http://server"), fake.modules())) as test_client:
        yield test_client


def test_a_document_answers_the_most_similar_documents_and_stores_nothing(
    client: TestClient, fake: FakeModules
) -> None:
    answer = client.post("/similar", json={"file": file("plan.pdf")})
    assert answer.status_code == 200
    found = answer.json()
    assert found["file"]["kind"] == "documento" and found["file"]["headings"] == ["Evaluación"]
    [document] = found["documents"]
    assert document["sha256"] == "a" * 64 and document["scores"]["structure"] == 1.0
    assert document["shared_headings"] == ["evaluacion"] and document["matches"][0]["text"] == "texto f1"
    assert set(found["seconds"]) == {"read", "search"}
    assert not any(path == "/data/batch" for _, path, _ in fake.requests)


def test_a_picture_that_is_not_a_document_is_422(client: TestClient, fake: FakeModules) -> None:
    fake.preview = {"name": "gato.jpg", "pages": 1, "truncated": False, "text": "", "sections": []}
    answer = client.post("/similar", json={"file": file("gato.jpg", b"jpg")})
    assert answer.status_code == 422 and "doesn't look like a document" in answer.json()["detail"]


@pytest.mark.parametrize(
    "body",
    [
        {"file": file("cancion.mp3")},
        {"file": file("plan.pdf"), "k": 0},
        {"file": file("plan.pdf"), "order": "random"},
        {"file": {"name": "plan.pdf", "content": "no es base64!"}},
        {"file": file("plan.pdf"), "other": 1},
    ],
    ids=["another type", "k", "order", "not base64", "unknown key"],
)
def test_a_wrong_body_is_422(client: TestClient, body: dict[str, object]) -> None:
    assert client.post("/similar", json=body).status_code == 422


def test_parsing_down_is_503(client: TestClient, fake: FakeModules) -> None:
    fake.preview_status = 503
    assert client.post("/similar", json={"file": file("plan.pdf")}).status_code == 503
