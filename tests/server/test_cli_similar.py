"""`prueba-chunking similar` (feature 065): what it sends to POST /consultas/similar and what it prints."""

import base64
import io
import json
from pathlib import Path

import httpx

from server.ask import FAILED, NO_SERVER, OK
from server.cli import create_parser
from server.similar import similar

ANSWER = {
    "file": {
        "name": "plan.pdf",
        "kind": "documento",
        "pages": 2,
        "truncated": False,
        "characters": 900,
        "headings": ["Objetivos", "Evaluación"],
    },
    "documents": [
        {
            "sha256": "a" * 64,
            "name": "BIOQUÍMICA",
            "activity_code": None,
            "origin": "2024/x.pdf",
            "code": "020055",
            "scores": {"content": 0.74, "structure": 0.64, "combined": 0.71},
            "matches": [{"text": "Rutas metabólicas", "headings": [], "pages": [2], "score": 0.8}],
            "shared_headings": ["objetivos", "evaluacion"],
        }
    ],
    "model": "minilm",
    "seconds": {"read": 3.2, "search": 1.1},
}


def run(arguments: list[str], handler: httpx.BaseTransport) -> tuple[int, str, str]:
    args = create_parser().parse_args(["similar", *arguments])
    out, err = io.StringIO(), io.StringIO()

    def client(url: str, timeout: float) -> httpx.Client:
        return httpx.Client(base_url=url, timeout=timeout, transport=handler)

    return similar(args, client, out, err), out.getvalue(), err.getvalue()


def answering(status: int, body: object, sent: list[tuple[str, object]]) -> httpx.MockTransport:
    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request.url.path, json.loads(request.content)))
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handle)


def test_it_sends_the_file_and_prints_the_similar_documents(tmp_path: Path) -> None:
    file = tmp_path / "plan.pdf"
    file.write_bytes(b"%PDF-1.4")
    sent: list[tuple[str, object]] = []
    code, out, _ = run([str(file), "--k", "5", "--order", "structure"], answering(200, ANSWER, sent))
    assert code == OK
    [(path, body)] = sent
    assert path == "/consultas/similar"
    assert body == {
        "file": {"name": "plan.pdf", "mime": "application/pdf", "content": base64.b64encode(b"%PDF-1.4").decode()},
        "order": "structure",
        "k": 5,
    }
    assert "1. BIOQUÍMICA · PIAA 020055 · 2024/x.pdf · combinado 0.71" in out
    assert "títulos en común: objetivos, evaluacion" in out and "Rutas metabólicas" in out


def test_a_picture_that_is_not_a_document_says_why(tmp_path: Path) -> None:
    file = tmp_path / "gato.jpg"
    file.write_bytes(b"jpg")
    code, _, err = run([str(file)], answering(422, {"detail": "the image doesn't look like a document"}, []))
    assert code == FAILED and "No se puede comparar" in err


def test_a_missing_file_fails_before_sending(tmp_path: Path) -> None:
    sent: list[tuple[str, object]] = []
    code, _, err = run([str(tmp_path / "no.pdf")], answering(200, ANSWER, sent))
    assert code == FAILED and sent == [] and "archivo" in err


def test_without_a_server_it_says_how_to_start_one(tmp_path: Path) -> None:
    file = tmp_path / "plan.pdf"
    file.write_bytes(b"%PDF")

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    code, _, err = run([str(file)], httpx.MockTransport(refuse))
    assert code == NO_SERVER and "prueba-chunking serve" in err
