"""Attachments of a question (feature 048, phase 2) on TestClient, with embeddings, llm, data and parsing as FakeModules
behind an httpx.MockTransport: a document searches by its pieces, an image by its description, and nothing of the
files is stored but their names."""

import base64
from collections.abc import Iterator

import pytest
from consultas_fakes import DESCRIPTION, FakeModules, admitted, hit
from fastapi.testclient import TestClient

from consultas.api import ApiSettings, create_app
from consultas.config import ATTACHMENT_QUESTION, DESCRIBE_PROMPT, MAX_ATTACHMENTS

PDF, PNG = b"%PDF-1.4 un plan", b"\x89PNG imagen"


def attached(name: str, content: bytes, mime: str | None = None) -> dict[str, str]:
    found = {"name": name, "content": base64.b64encode(content).decode()}
    if mime is not None:
        found["mime"] = mime
    return found


@pytest.fixture
def fake() -> FakeModules:
    return FakeModules()


@pytest.fixture
def client(fake: FakeModules) -> Iterator[TestClient]:
    with TestClient(create_app(ApiSettings("http://server"), fake.modules())) as test_client:
        yield test_client


def sent(fake: FakeModules, path: str) -> list[object]:
    return [body for _, at, body in fake.requests if at == path]


def test_a_document_searches_by_its_pieces_and_joins_them_by_best_score(client: TestClient, fake: FakeModules) -> None:
    fake.searches = [[hit("f1", 0.5), hit("f2", 0.4)], [hit("f1", 0.9), hit("f3", 0.6)]]
    answer = client.post("/ask", json={"attachments": [attached("plan.pdf", PDF)]})
    assert answer.status_code == 200
    found = answer.json()
    assert [(s["id"], s["score"]) for s in found["sources"]] == [("f1", 0.9), ("f3", 0.6), ("f2", 0.4)]
    [preview] = sent(fake, "/parsing/preview")
    assert isinstance(preview, dict) and preview["name"] == "plan.pdf" and preview["mime"] == "application/pdf"
    texts = [b for b in sent(fake, "/embeddings/vectors") if isinstance(b, dict) and len(b["texts"]) > 1]
    assert [b["texts"] for b in texts] == [["Evaluación\nDos parciales.", "Proyecto\nUna entrega."]]
    [use] = found["attachments"]
    assert (use["name"], use["kind"], use["pieces"], use["truncated"]) == ("plan.pdf", "documento", 2, False)


def test_the_question_is_the_default_one_without_text_and_only_names_are_stored(
    client: TestClient, fake: FakeModules
) -> None:
    fake.hits = [hit("f1", 0.8)]
    found = client.post("/ask", json={"attachments": [attached("plan.pdf", PDF)]}).json()
    stored = fake.nodes[("CONSULTA", found["consulta"])]
    assert stored["pregunta"] == ATTACHMENT_QUESTION
    assert (stored["adjuntos"], stored["tipos_adjuntos"], stored["trozos_busqueda"]) == (
        ["plan.pdf"],
        ["application/pdf"],
        2,
    )
    assert stored["caracteres_busqueda"] == len("Evaluación\nDos parciales.") + len("Proyecto\nUna entrega.")
    content = base64.b64encode(PDF).decode()
    assert not any(content in str(value) for node in fake.nodes.values() for value in node.values())
    chat = client.get(f"/chats/{found['chat']}").json()
    assert chat["questions"][0]["attachments"] == ["plan.pdf"]


def test_with_its_text_the_question_searches_too(client: TestClient, fake: FakeModules) -> None:
    fake.searches = [[hit("q1", 0.7)], [hit("f1", 0.6)], [hit("f2", 0.5)]]
    found = client.post("/search", json={"question": "evaluación", "attachments": [attached("plan.pdf", PDF)]}).json()
    assert [s["id"] for s in found] == ["q1", "f1", "f2"]
    assert not any(label in ("CHAT", "CONSULTA") for label, _ in fake.nodes)


def test_an_image_searches_by_what_the_vision_model_sees(client: TestClient, fake: FakeModules) -> None:
    fake.hits = [hit("f1", 0.8)]
    found = client.post("/ask", json={"question": "¿Y esto?", "attachments": [attached("foto.png", PNG)]}).json()
    describe, answer = sent(fake, "/llm/chat")
    assert isinstance(describe, dict) and describe["model"] == "qwen2.5vl:3b"
    assert describe["messages"] == [
        {"role": "user", "content": DESCRIBE_PROMPT, "images": [base64.b64encode(PNG).decode()]}
    ]
    texts = [b["texts"] for b in sent(fake, "/embeddings/vectors") if isinstance(b, dict)]
    assert [DESCRIPTION] in texts
    assert isinstance(answer, dict) and "images" not in answer["messages"][-1]  # qwen doesn't see images
    assert DESCRIPTION in answer["messages"][-1]["content"]
    assert found["attachments"][0]["description"] == DESCRIPTION


def test_the_image_goes_to_the_answer_if_its_model_sees(client: TestClient, fake: FakeModules) -> None:
    fake.hits, fake.active_model = [hit("f1", 0.8)], "qwen2.5vl:3b"
    client.post("/ask", json={"question": "¿Y esto?", "attachments": [attached("foto.png", PNG, "image/png")]})
    answer = sent(fake, "/llm/chat")[-1]
    assert isinstance(answer, dict) and answer["messages"][-1]["images"] == [base64.b64encode(PNG).decode()]


@pytest.mark.parametrize(
    "models",
    [[admitted("qwen"), admitted("qwen2.5vl:3b", vision=True, installed=False)], [admitted("qwen")]],
    ids=["not downloaded", "none admitted"],
)
def test_without_a_vision_model_an_image_is_503_saying_so(
    client: TestClient, fake: FakeModules, models: list[dict[str, object]]
) -> None:
    fake.models = models
    answer = client.post("/ask", json={"question": "a", "attachments": [attached("foto.png", PNG)]})
    assert answer.status_code == 503 and "vision model" in answer.json()["detail"]
    assert not any(label == "CONSULTA" for label, _ in fake.nodes)


def test_another_vision_model_downloaded_describes_it(client: TestClient, fake: FakeModules) -> None:
    fake.models = [admitted("qwen2.5vl:3b", vision=True, installed=False), admitted("llava", vision=True)]
    client.post("/search", json={"question": "a", "attachments": [attached("foto.png", PNG)]})
    describe = sent(fake, "/llm/chat")[0]
    assert isinstance(describe, dict) and describe["model"] == "llava"


@pytest.mark.parametrize(
    "attachments",
    [
        [attached("a.pdf", PDF)] * (MAX_ATTACHMENTS + 1),
        [attached("a.txt", b"texto")],
        [{"name": "a.pdf", "content": "no es base64!"}],
        [{"name": "a.pdf", "content": "eA==", "other": 1}],
    ],
    ids=["too many", "another type", "not base64", "unknown key"],
)
def test_wrong_attachments_are_422(client: TestClient, fake: FakeModules, attachments: list[object]) -> None:
    assert client.post("/ask", json={"question": "a", "attachments": attachments}).status_code == 422
    assert sent(fake, "/parsing/preview") == []


def test_without_question_nor_attachments_it_is_422(client: TestClient) -> None:
    assert client.post("/ask", json={}).status_code == 422


@pytest.mark.parametrize(("status", "code"), [(503, 503), (409, 503), (422, 422)], ids=["down", "busy", "unreadable"])
def test_parsing_failing_has_its_code(client: TestClient, fake: FakeModules, status: int, code: int) -> None:
    fake.preview_status = status
    answer = client.post("/ask", json={"attachments": [attached("plan.pdf", PDF)]})
    assert answer.status_code == code
    if code == 503:
        assert answer.json()["detail"].startswith("parsing is not answering")


def test_a_document_without_text_is_422(client: TestClient, fake: FakeModules) -> None:
    fake.preview = {**fake.preview, "sections": []}
    assert client.post("/ask", json={"attachments": [attached("plan.pdf", PDF)]}).status_code == 422


def _from(sha: str, id: str, score: float) -> dict[str, object]:
    return {**hit(id, score), "sha256": sha * 64, "origin": f"{sha}.pdf", "code": sha}


def _outline(sha: str, *headings: str) -> dict[str, object]:
    return {
        "sha256": sha * 64,
        "name": sha.upper(),
        "activity_code": None,
        "origin": f"{sha}.pdf",
        "code": sha,
        "headings": list(headings),
    }


def test_a_document_is_answered_with_the_official_documents_most_like_it(client: TestClient, fake: FakeModules) -> None:
    # "b" matches one piece best (the template text every PIAA shares), but "a" is close to the whole plan and has
    # its titles; "d" is the least alike and its chunks aren't cited (feature 065 in the chat)
    fake.searches = [
        [_from("b", "b1", 0.95), _from("a", "a1", 0.9), _from("c", "c1", 0.5), _from("d", "d1", 0.45)],
        [_from("a", "a2", 0.8), _from("b", "b2", 0.3), _from("c", "c2", 0.2), _from("d", "d2", 0.1)],
    ]
    fake.outlines = [_outline("a", "Evaluación", "Proyecto"), _outline("b"), _outline("c"), _outline("d")]
    found = client.post("/ask", json={"attachments": [attached("plan.pdf", PDF)]}).json()
    [similar] = found["similar"]
    assert similar["name"] == "plan.pdf"
    assert [d["code"] for d in similar["documents"]] == ["a", "b", "c"]
    assert similar["documents"][0]["shared_headings"] == ["evaluacion", "proyecto"]
    assert {s["code"] for s in found["sources"]} == {"a", "b", "c"}
    [chat] = sent(fake, "/llm/chat")
    assert isinstance(chat, dict)
    prompt = str(chat["messages"][-1]["content"])
    assert "Documentos oficiales más parecidos a plan.pdf" in prompt and "1. A · PIAA a · a.pdf" in prompt
    assert "títulos en común: evaluacion, proyecto" in prompt


def test_documents_without_an_outline_in_data_are_ranked_by_their_content(
    client: TestClient, fake: FakeModules
) -> None:
    fake.searches = [[_from("b", "b1", 0.9)], [_from("d", "d1", 0.8)]]
    found = client.post("/ask", json={"attachments": [attached("plan.pdf", PDF)]}).json()
    assert [d["code"] for d in found["similar"][0]["documents"]] == ["b", "d"]
    assert {s["code"] for s in found["sources"]} == {"b", "d"}


# Feature 066: a question about documents rather than about what they say.


def test_documents_with_only_titles_are_listed_without_the_llm(client: TestClient, fake: FakeModules) -> None:
    fake.sparse = [
        {
            "sha256": "e" * 64,
            "name": None,
            "origin": "x/2025-01-24-07.58.25.000000_Etica.doc",
            "code": "020055",
            "sections": 4,
            "max_lines": 1,
            "lines": 2,
        },
    ]
    question = "dame todos los documentos que solo tengan títulos y un par o menos de renglones"
    found = client.post("/ask", json={"question": question}).json()
    assert found["listing"]["kind"] == "sparse" and found["listing"]["total"] == 1
    assert [d["code"] for d in found["listing"]["documents"]] == ["020055"]
    assert "Encontré 1 documento con títulos con 2 renglones o menos" in found["answer"]
    assert "1. Etica.doc · PIAA 020055" in found["answer"]
    assert found["found"] is True and found["model"] is None and not sent(fake, "/llm/chat")
    [request] = sent(fake, "/data/documents/sparse")
    assert isinstance(request, dict) and request["max_lines"] == 2


def test_a_document_named_by_its_piaa_is_shown_and_answered_from(client: TestClient, fake: FakeModules) -> None:
    fake.outlines = [_outline("a", "Objetivos"), _outline("b", "Objetivos")]
    fake.outlines[0]["code"] = "014352"
    fake.hits = [_from("a", "a1", 0.9)]
    found = client.post("/ask", json={"question": "¿de qué trata el PIAA 014352?"}).json()
    assert [d["code"] for d in found["documents"]] == ["014352"]
    assert found["similar"] == []
    [search] = sent(fake, "/data/vectors/search")
    assert isinstance(search, dict) and search["sha256s"] == ["a" * 64]


def test_the_documents_like_a_named_one_leave_out_its_own_versions(client: TestClient, fake: FakeModules) -> None:
    fake.outlines = [_outline("a", "Objetivos", "Evaluación"), _outline("b", "Objetivos", "Evaluación"), _outline("c")]
    fake.outlines[0]["code"] = "014352"
    fake.texts = {
        "a" * 64: {"sha256": "a" * 64, "sections": [{"headings": ["Objetivos"], "chunks": [{"text": "Leer."}]}]}
    }
    fake.hits = [_from("a", "a1", 0.9), _from("b", "b1", 0.8)]
    found = client.post("/ask", json={"question": "¿hay documentos parecidos al PIAA 014352?"}).json()
    [similar] = found["similar"]
    assert [d["code"] for d in similar["documents"]] == ["b"]
    assert similar["documents"][0]["scores"]["structure"] == 1.0


def test_a_later_question_lists_the_documents_with_the_structure_of_the_one_attached(
    client: TestClient, fake: FakeModules
) -> None:
    fake.preview = {
        **fake.preview,
        "sections": [
            {"headings": ["Objetivos"], "text": "Uno.", "pages": [1]},
            {"headings": ["Evaluación"], "text": "Dos.", "pages": [1]},
        ],
    }
    fake.outlines = [_outline("a", "Objetivos", "Evaluación"), _outline("b", "Justificación")]
    first = client.post("/ask", json={"attachments": [attached("plan.pdf", PDF)]}).json()
    later = client.post("/ask", json={"question": "dame los que tengan la misma estructura", "chat": first["chat"]})
    listing = later.json()["listing"]
    assert listing["kind"] == "structure" and [d["code"] for d in listing["documents"]] == ["a"]


def test_a_document_asked_to_be_seen_is_answered_with_its_name_when_nothing_of_it_is_found(
    client: TestClient, fake: FakeModules
) -> None:
    fake.outlines = [_outline("a", "Objetivos")]
    fake.outlines[0]["code"] = "014352"
    found = client.post("/ask", json={"question": "muéstrame el PIAA 014352"}).json()
    assert found["answer"].startswith("Aquí está A (PIAA 014352)") and found["found"] is True
    assert not sent(fake, "/llm/chat")


def test_asking_for_a_document_shows_it_without_the_llm(client: TestClient, fake: FakeModules) -> None:
    fake.outlines = [_outline("a", "Objetivos")]
    fake.outlines[0]["origin"] = "2026/x/2026-06-13-08.25.14.000000_9924G8F-BasesDatosRelacionales-v2.pdf"
    fake.hits = [_from("a", "a1", 0.9)]
    found = client.post("/ask", json={"question": "dame el pia de base de datos relacionales"}).json()
    assert [d["sha256"] for d in found["documents"]] == ["a" * 64]
    assert found["answer"].startswith("Aquí está A") and found["sources"] == []
    assert not sent(fake, "/llm/chat")


def test_a_chat_opened_again_has_what_its_answers_showed(client: TestClient, fake: FakeModules) -> None:
    fake.outlines = [_outline("a", "Objetivos")]
    fake.outlines[0]["code"] = "014352"
    fake.hits = [_from("a", "a1", 0.9)]
    shown = client.post("/ask", json={"question": "muéstrame el PIAA 014352"}).json()
    asked = client.post("/ask", json={"question": "¿de qué trata el PIAA 014352?", "chat": shown["chat"]}).json()
    assert asked["sources"]
    stored = {q["question"]: q for q in client.get(f"/chats/{shown['chat']}").json()["questions"]}
    first, second = stored["muéstrame el PIAA 014352"], stored["¿de qué trata el PIAA 014352?"]
    assert [d["code"] for d in first["view"]["documents"]] == ["014352"]
    [source] = second["sources"]
    assert (source["sha256"], source["origin"], source["code"]) == ("a" * 64, "a.pdf", "a")


def test_a_compared_panel_shows_the_document_as_the_chat_does(client: TestClient, fake: FakeModules) -> None:
    fake.outlines = [_outline("a", "Objetivos")]
    fake.outlines[0]["code"] = "014352"
    fake.models = [admitted("llama3.1:8b")]
    body = {"question": "muéstrame el PIAA 014352", "panels": [{"llm": {"model": "llama3.1:8b"}}]}
    compared = client.post("/compare", json=body)
    assert compared.status_code == 200, compared.text
    [panel] = compared.json()["panels"]
    assert [d["code"] for d in panel["answer"]["view"]["documents"]] == ["014352"]
    stored = client.get(f"/comparisons/{compared.json()['comparison']}").json()
    assert [d["code"] for d in stored["panels"][0]["answer"]["view"]["documents"]] == ["014352"]
