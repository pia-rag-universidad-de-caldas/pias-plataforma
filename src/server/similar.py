"""`prueba-chunking similar ARCHIVO` (feature 065): a document, or a photo or scan of one, to POST /consultas/similar of
a server that already runs, and the most similar official documents, in Spanish. It starts nothing."""

import argparse
import re
import sys
from collections.abc import Mapping
from typing import TextIO

import httpx

from common.config import CONSULTAS_PATH

from .ask import FAILED, NO_SERVER, OK, AttachmentError, ClientFactory, Json, _client, _detail, attachment

SIMILAR_TIMEOUT = 600.0  # seconds: OCR of a picture and the reading of a long document take long
ORDERS = ("combined", "content", "structure")
MATCH_WIDTH = 160  # characters of a similar chunk shown
KINDS = {"documento": "documento", "imagen": "imagen de documento"}


def _file_name(origin: Json) -> str:
    """The file's name without folders nor the corpus's date prefix ("2025-01-24-07.58.25.000000_")."""
    name = str(origin or "").replace("\\", "/").rsplit("/", 1)[-1]
    return re.sub(r"^\d{4}-\d{2}-\d{2}-[\d.]+_", "", name)


def _score(value: Json) -> str:
    return f"{value:.2f}" if isinstance(value, (int, float)) else "-"


def document_line(number: int, document: Mapping[str, Json]) -> str:
    """`1. BIOQUÍMICA · PIAA 020055 · 2024/x.pdf · combinado 0.71 (contenido 0.74 · estructura 0.64)`."""
    scores = document.get("scores")
    scores = scores if isinstance(scores, Mapping) else {}
    facts = [
        str(document.get("name") or _file_name(document.get("origin")) or "(sin nombre)"),
        f"PIAA {document['code']}" if document.get("code") else "",
        str(document.get("origin") or document.get("sha256") or ""),
        f"combinado {_score(scores.get('combined'))} (contenido {_score(scores.get('content'))}"
        f" · estructura {_score(scores.get('structure'))})",
    ]
    return f"{number}. " + " · ".join(f for f in facts if f)


def show(answer: Mapping[str, Json], out: TextIO) -> None:
    read = answer.get("file")
    read = read if isinstance(read, Mapping) else {}
    kind = KINDS.get(str(read.get("kind")), str(read.get("kind") or ""))
    headings = read.get("headings")
    titles = len(headings) if isinstance(headings, list) else 0
    partial = " · leído en parte" if read.get("truncated") else ""
    print(f"{read.get('name')} · {kind} · {read.get('characters')} caracteres · {titles} títulos{partial}", file=out)
    print(file=out)
    documents = answer.get("documents")
    documents = [d for d in documents if isinstance(d, Mapping)] if isinstance(documents, list) else []
    if not documents:
        print("Ningún documento del corpus se parece (¿el corpus tiene vectores con el modelo activo?).", file=out)
    for number, document in enumerate(documents, 1):
        print(document_line(number, document), file=out)
        shared = document.get("shared_headings")
        if isinstance(shared, list) and shared:
            print(f"     títulos en común: {', '.join(str(t) for t in shared)}", file=out)
        matches = document.get("matches")
        for match in matches if isinstance(matches, list) else []:
            if isinstance(match, Mapping):
                text = " ".join(str(match.get("text") or "").split())
                more = "…" if len(text) > MATCH_WIDTH else ""
                print(f"     [{_score(match.get('score'))}] {text[:MATCH_WIDTH]}{more}", file=out)
    seconds = answer.get("seconds")
    seconds = seconds if isinstance(seconds, Mapping) else {}
    timing = " · ".join(
        f"{name} {value:.1f} s"
        for name, value in (("lectura", seconds.get("read")), ("búsqueda", seconds.get("search")))
        if isinstance(value, (int, float))
    )
    print(file=out)
    print(f"Modelo de embeddings: {answer.get('model')}" + (f" · {timing}" if timing else ""), file=out)


def _failure(response: httpx.Response, url: str) -> str:
    detail = _detail(response)
    if response.status_code == 503:
        return f"Un módulo no responde: {detail}"
    if response.status_code == 404 and detail == "Not Found":
        return f"El servidor de {url} no tiene {CONSULTAS_PATH}/similar: ¿es una versión anterior a la 065?"
    if response.status_code == 413:
        return f"El archivo pesa demasiado para el servidor: {detail}"
    if response.status_code == 422:
        return f"No se puede comparar: {detail}"
    return f"El servidor respondió {response.status_code}: {detail}"


def similar(
    args: argparse.Namespace,
    client: ClientFactory = _client,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """0 with the documents; 1 if the server answered an error or the file can't be read; 2 if there is no server."""
    out, err = out or sys.stdout, err or sys.stderr
    try:
        sent: dict[str, object] = {"file": attachment(args.file), "order": args.order}
    except AttachmentError as error:
        print(str(error).replace("el adjunto", "el archivo"), file=err)
        return FAILED
    if args.k is not None:
        sent["k"] = args.k
    try:
        with client(args.url, args.timeout) as http:
            response = http.post(f"{CONSULTAS_PATH}/similar", json=sent)
    except httpx.TimeoutException:
        print(f"El servidor de {args.url} no respondió en {args.timeout:.0f} s (prueba con --timeout).", file=err)
        return FAILED
    except httpx.HTTPError as error:
        print(
            f"No hay un servidor en {args.url} ({error}). Levántalo con `prueba-chunking serve` (o la consola) "
            "o di dónde está con --url.",
            file=err,
        )
        return NO_SERVER
    if not response.is_success:
        print(_failure(response, args.url), file=err)
        return FAILED
    try:
        answer: Json = response.json()
    except ValueError:
        answer = None
    if not isinstance(answer, Mapping):
        print(f"El servidor respondió algo que no es una respuesta: {response.text[:300]}", file=err)
        return FAILED
    show(answer, out)
    return OK


def add_parser(sub: "argparse._SubParsersAction[argparse.ArgumentParser]", default_url: str) -> None:
    parser = sub.add_parser(
        "similar",
        help="the official documents most similar to a document or a photo of one (POST /consultas/similar)",
    )
    parser.add_argument(
        "file", help="a document (pdf, docx, doc) or a photo or scan of one (png, jpg, jpeg, webp, tiff, bmp)"
    )
    parser.add_argument("--k", type=int, help="how many documents (default 10, at most 50)")
    parser.add_argument(
        "--order", choices=ORDERS, default="combined", help="by content, by structure or both (default combined)"
    )
    parser.add_argument("--url", default=default_url, help=f"where the server is (default {default_url})")
    parser.add_argument(
        "--timeout", type=float, default=SIMILAR_TIMEOUT, help=f"seconds to wait (default {SIMILAR_TIMEOUT:.0f})"
    )
    parser.set_defaults(function=similar)
