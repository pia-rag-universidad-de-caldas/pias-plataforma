"""`prueba-chunking images` and `prueba-chunking evaluate-images` (feature 064): what they send to
POST /consultas/images/... and what they print, with a fake transport."""

import base64
import io
import json
from pathlib import Path

import httpx
import pytest

from server.ask import ClientFactory
from server.cli import COMMANDS, create_parser
from server.evaluate_images import Case, Score, evaluate_images, rank, read_cases
from server.images import FAILED, NO_SERVER, OK, images

HIT = {
    "id": "f" * 64,
    "score": 0.62,
    "name": "krebs.png",
    "file": "BIOQUIMICA/krebs.png",
    "mime": "image/png",
    "description": "ciclo de krebs",
    "courses": ["BIOQUIMICA"],
    "course_names": ["BIOQUÍMICA"],
    "sha256s": ["a" * 64],
}
SEARCH = {"strategy": "direct", "query": "text", "images": [HIT], "model": "siglip", "seconds": 0.4, "courses": []}
ANSWER = {
    "strategy": "direct",
    "answer": "Es el ciclo de Krebs [1].",
    "sources": [{"id": "f1", "score": 0.8, "sha256": "a" * 64, "code": "020055", "pages": [2]}],
    "chat": "c1",
    "consulta": "q1",
    "model": "qwen",
    "found": True,
    "seconds": {"search": 0.2, "answer": 1.0},
    "images": [HIT],
    "description": None,
}


type Sent = list[tuple[str, dict[str, object]]]


def transport(status: int, body: object, sent: Sent | None = None) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        if sent is not None:
            sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handle)


def factory(handler: httpx.MockTransport) -> ClientFactory:
    def client(url: str, timeout: float) -> httpx.Client:
        return httpx.Client(base_url=url, timeout=timeout, transport=handler)

    return client


def run(arguments: list[str], handler: httpx.MockTransport) -> tuple[int, str, str]:
    args = create_parser().parse_args(["images", *arguments])
    out, err = io.StringIO(), io.StringIO()
    return images(args, factory(handler), out, err), out.getvalue(), err.getvalue()


@pytest.fixture
def photo(tmp_path: Path) -> Path:
    found = tmp_path / "foto.png"
    found.write_bytes(b"\x89PNG foto")
    return found


def test_both_commands_are_known() -> None:
    assert {"images", "evaluate-images"} <= COMMANDS


def test_a_text_searches_pictures(photo: Path) -> None:
    sent: Sent = []
    code, out, _ = run(["ciclo de krebs", "--k", "3"], transport(200, SEARCH, sent))
    assert code == OK and sent == [
        ("/consultas/images/search", {"strategy": "direct", "text": "ciclo de krebs", "k": 3})
    ]
    assert "1. krebs.png · BIOQUÍMICA · puntaje 0.62" in out and "BIOQUIMICA/krebs.png" in out
    assert f"/imagenes/images/<id>/file (la primera: {HIT['id']})" in out


def test_an_image_searches_pictures_by_the_bridge(photo: Path) -> None:
    sent: Sent = []
    found = {**SEARCH, "strategy": "bridge", "query": "image", "description": "un diagrama", "model": None}
    code, out, _ = run(["--image", str(photo), "--strategy", "bridge"], transport(200, found, sent))
    [(path, body)] = sent
    assert code == OK and path == "/consultas/images/search"
    assert body == {
        "strategy": "bridge",
        "image": {"name": "foto.png", "mime": "image/png", "content": base64.b64encode(b"\x89PNG foto").decode()},
    }
    assert "Lo que vio el modelo de visión: un diagrama" in out


def test_an_image_with_a_text_or_ask_is_asked(photo: Path) -> None:
    sent: Sent = []
    code, out, _ = run(["--image", str(photo), "¿qué es?", "--chat", "c0"], transport(200, ANSWER, sent))
    [(path, body)] = sent
    assert code == OK and path == "/consultas/images/ask"
    assert isinstance(body, dict) and (body["question"], body["chat"]) == ("¿qué es?", "c0")
    assert "Es el ciclo de Krebs [1]." in out and "Imágenes del corpus cuyas materias se consultaron" in out
    sent.clear()
    assert run(["--image", str(photo), "--ask"], transport(200, ANSWER, sent))[0] == OK
    assert sent[0][0] == "/consultas/images/ask"


def test_nothing_to_search_or_ask_without_an_image_fails() -> None:
    assert run([], transport(200, SEARCH))[0] == FAILED
    assert run(["texto", "--ask"], transport(200, SEARCH))[0] == FAILED
    code, _, err = run(["--image", "no/esta.png"], transport(200, SEARCH))
    assert code == FAILED and "no/esta.png" in err


def test_no_pictures_says_how_to_embed_them() -> None:
    code, out, _ = run(["algo"], transport(200, {**SEARCH, "images": []}))
    assert code == OK and "POST /imagenes/runs" in out


def test_errors_of_the_server_and_no_server() -> None:
    code, _, err = run(["algo"], transport(503, {"detail": "imagenes is not answering: no model"}))
    assert code == FAILED and "Un módulo no responde: imagenes" in err

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    code, _, err = run(["algo"], httpx.MockTransport(refuse))
    assert code == NO_SERVER and "prueba-chunking serve" in err


# evaluate-images


def test_the_rank_is_that_of_the_first_picture_of_an_expected_course() -> None:
    other = {**HIT, "courses": ["FISICA"], "course_names": ["FÍSICA"]}
    assert rank([other, HIT], frozenset({"BIOQUIMICA"})) == 2
    assert rank([other], frozenset({"BIOQUIMICA"})) is None
    assert rank([{**HIT, "courses": []}], frozenset({"BIOQUIMICA"})) == 1  # by its course's name, folded


def test_recall_and_mrr_count_only_the_answered_cases() -> None:
    score = Score("direct", 5, [1, 2, None, 4], errors=1)
    assert (score.answered, score.recall, round(score.mrr, 4)) == (4, 0.75, round((1 + 0.5 + 0.25) / 4, 4))
    assert (Score("bridge", 5).recall, Score("bridge", 5).mrr) == (0.0, 0.0)


def cases(tmp_path: Path, content: object) -> Path:
    file = tmp_path / "casos.json"
    file.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    return file


def test_the_cases_are_read_with_their_images_beside_the_file(tmp_path: Path, photo: Path) -> None:
    listed = [{"text": "krebs", "expected": "Bioquímica"}, {"image": "foto.png", "expected": ["FÍSICA"]}]
    file = cases(tmp_path, {"k": 3, "cases": listed})
    found, k = read_cases(str(file))
    assert k == 3
    assert found == [
        Case("krebs", None, frozenset({"BIOQUIMICA"})),
        Case(None, str(photo.resolve()), frozenset({"FISICA"})),
    ]


@pytest.mark.parametrize(
    "content",
    [[], {"cases": []}, [{"expected": ["X"]}], [{"text": "a", "image": "b", "expected": ["X"]}], [{"text": "a"}]],
)
def test_wrong_cases_fail_saying_why(tmp_path: Path, content: object) -> None:
    args = create_parser().parse_args(["evaluate-images", str(cases(tmp_path, content))])
    err = io.StringIO()
    assert evaluate_images(args, factory(transport(200, SEARCH)), io.StringIO(), err) == FAILED and err.getvalue()


def test_an_evaluation_compares_both_strategies(tmp_path: Path, photo: Path) -> None:
    listed = [{"text": "krebs", "expected": ["BIOQUIMICA"]}, {"image": "foto.png", "expected": ["FISICA"]}]
    file = cases(tmp_path, listed)
    sent: Sent = []

    def handle(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append((request.url.path, body))
        if body["strategy"] == "bridge" and "image" in body:
            return httpx.Response(503, json={"detail": "llm has no vision model"})
        return httpx.Response(200, json=SEARCH)

    output = tmp_path / "resultados.json"
    args = create_parser().parse_args(["evaluate-images", str(file), "--k", "4", "--output", str(output)])
    out = io.StringIO()
    assert evaluate_images(args, factory(httpx.MockTransport(handle)), out, io.StringIO()) == OK
    assert len(sent) == 4 and all(body["k"] == 4 for _, body in sent)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["strategies"]["direct"] == {"answered": 2, "errors": 0, "recall": 0.5, "mrr": 0.5, "ranks": [1, None]}
    assert report["strategies"]["bridge"]["errors"] == 1
    assert "Recall@4" in out.getvalue() and "llm has no vision model" in out.getvalue()


def test_an_evaluation_without_a_server_says_how_to_start_it(tmp_path: Path) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    args = create_parser().parse_args(["evaluate-images", str(cases(tmp_path, [{"text": "a", "expected": "B"}]))])
    err = io.StringIO()
    assert evaluate_images(args, factory(httpx.MockTransport(refuse)), io.StringIO(), err) == NO_SERVER
