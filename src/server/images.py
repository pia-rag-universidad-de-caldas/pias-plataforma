"""`prueba-chunking images` (feature 064): the queries with pictures, to a server that already runs, in Spanish.

    prueba-chunking images "ciclo de krebs"                  texto → imágenes   (POST /consultas/images/search)
    prueba-chunking images --image foto.png                  imagen → imágenes
    prueba-chunking images --image foto.png --ask            imagen → texto     (POST /consultas/images/ask)
    prueba-chunking images --image foto.png "¿qué es?"       imagen → texto, with that question
    ... --strategy bridge                                    by the text instead of SigLIP 2's shared space

It starts nothing: without a server it says how to start one.
"""

import argparse
import sys
from collections.abc import Mapping
from typing import TextIO

import httpx

from common.config import CONSULTAS_PATH, IMAGENES_PATH

from .ask import AttachmentError, ClientFactory, Json, _client, _detail, attachment, show

IMAGES_TIMEOUT = 600.0  # seconds: the first query loads the model (and may download it); an answer, a local LLM
STRATEGIES = ("direct", "bridge")
DESCRIPTION_WIDTH = 160  # characters of a picture's description shown

OK, FAILED, NO_SERVER = 0, 1, 2


def route(args: argparse.Namespace) -> str:
    """`ask` with --ask, or with an image and a text; `search` otherwise."""
    return "ask" if args.image and (args.ask or args.text) else "search"


def body(args: argparse.Namespace) -> dict[str, object]:
    """What the route receives from the options; AttachmentError if --image can't be read."""
    sent: dict[str, object] = {"strategy": args.strategy}
    if args.image:
        sent["image"] = attachment(args.image)
    if route(args) == "ask":
        if args.text:
            sent["question"] = args.text
        if args.chat:
            sent["chat"] = args.chat
    elif args.text:
        sent["text"] = args.text
    if args.k is not None:
        sent["k"] = args.k
    return sent


def _courses(hit: Mapping[str, Json]) -> str:
    names = hit.get("course_names")
    return ", ".join(str(n) for n in names) if isinstance(names, list) and names else "sin materia"


def picture_line(number: int, hit: Mapping[str, Json]) -> str:
    """`1. ciclo_de_krebs.png · BIOQUÍMICA · puntaje 0.62`."""
    score = hit.get("score")
    facts = [
        str(hit.get("name") or hit.get("id") or ""),
        _courses(hit),
        f"puntaje {score:.2f}" if isinstance(score, (int, float)) else "",
    ]
    return f"{number}. " + " · ".join(f for f in facts if f)


def show_pictures(hits: Json, url: str, out: TextIO) -> None:
    pictures = [h for h in hits if isinstance(h, Mapping)] if isinstance(hits, list) else []
    if not pictures:
        print(
            "Ninguna imagen: ¿ya se embebieron? Pon imágenes en las carpetas de data/imagenes/ y corre "
            f"POST {IMAGENES_PATH}/runs (o la consola).",
            file=out,
        )
        return
    for number, hit in enumerate(pictures, 1):
        print(f"  {picture_line(number, hit)}", file=out)
        description = " ".join(str(hit.get("description") or "").split())
        if description:
            cut = description[:DESCRIPTION_WIDTH] + ("…" if len(description) > DESCRIPTION_WIDTH else "")
            print(f"     {cut}", file=out)
        if hit.get("file"):
            print(f"     {hit['file']}", file=out)
    first = pictures[0].get("id")
    print(f"\nPara ver una: {url.rstrip('/')}{IMAGENES_PATH}/images/<id>/file (la primera: {first})", file=out)


def show_search(found: Mapping[str, Json], url: str, out: TextIO) -> None:
    query = "el texto" if found.get("query") == "text" else "la imagen"
    model = f" · {found['model']}" if found.get("model") else ""
    print(f"Imágenes más parecidas a {query} ({found.get('strategy')}{model}):", file=out)
    show_pictures(found.get("images"), url, out)
    courses = found.get("courses")
    named = [c for c in courses if isinstance(c, Mapping)] if isinstance(courses, list) else []
    if named:
        names = sorted({str(c.get("name") or c.get("sha256")) for c in named})
        print(f"\nSolo entre las de las materias que nombra el texto: {', '.join(names)}", file=out)
    if found.get("description"):
        print(f"\nLo que vio el modelo de visión: {found['description']}", file=out)
    sources = found.get("sources")
    if isinstance(sources, list) and sources:
        print(f"\nPor el puente: {len(sources)} fragmentos llevaron a sus documentos y sus materias.", file=out)
    seconds = found.get("seconds")
    if isinstance(seconds, (int, float)):
        print(f"\nBúsqueda: {seconds:.1f} s", file=out)


def show_answer(found: Mapping[str, Json], url: str, with_text: bool, out: TextIO) -> None:
    show(found, with_text, out)
    if found.get("description"):
        print(f"\nLo que vio el modelo de visión: {found['description']}", file=out)
    strategy = found.get("strategy")
    title = "cuyas materias se consultaron" if strategy == "direct" else "de las materias de los documentos citados"
    print(f"\nImágenes del corpus {title} ({strategy}):", file=out)
    show_pictures(found.get("images"), url, out)


def _failure(response: httpx.Response, url: str) -> str:
    detail = _detail(response)
    if response.status_code == 503:
        return f"Un módulo no responde: {detail}"
    if response.status_code == 404 and detail == "Not Found":
        return f"El servidor de {url} no tiene {CONSULTAS_PATH}/images: ¿es una versión anterior a la 064?"
    if response.status_code == 404:
        return f"No se encontró: {detail}"
    if response.status_code == 413:
        return f"La imagen pesa demasiado para el servidor: {detail}"
    if response.status_code == 422:
        return f"La consulta no es válida: {detail}"
    return f"El servidor respondió {response.status_code}: {detail}"


def post(args: argparse.Namespace, path: str, sent: dict[str, object], client: ClientFactory, err: TextIO) -> Json:
    """The answer of the server, or the code to exit with (FAILED, NO_SERVER) after saying why."""
    try:
        with client(args.url, args.timeout) as http:
            response = http.post(path, json=sent)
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
        found: Json = response.json()
    except ValueError:
        found = None
    if not isinstance(found, Mapping):
        print(f"El servidor respondió algo que no se esperaba: {response.text[:300]}", file=err)
        return FAILED
    return found


def images(
    args: argparse.Namespace,
    client: ClientFactory = _client,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """0 with what was found; 1 if the server answered an error; 2 if there is no server at --url."""
    out, err = out or sys.stdout, err or sys.stderr
    if not args.text and not args.image:
        print("Falta el texto o la imagen (--image).", file=err)
        return FAILED
    if args.ask and not args.image:
        print("--ask pregunta por una imagen: falta --image.", file=err)
        return FAILED
    try:
        sent = body(args)
    except AttachmentError as error:
        print(error, file=err)
        return FAILED
    kind = route(args)
    found = post(args, f"{CONSULTAS_PATH}/images/{kind}", sent, client, err)
    if not isinstance(found, Mapping):
        return int(found)
    if kind == "ask":
        show_answer(found, args.url, args.sources, out)
    else:
        show_search(found, args.url, out)
    return OK


def add_parser(sub: "argparse._SubParsersAction[argparse.ArgumentParser]", default_url: str) -> None:
    parser = sub.add_parser(
        "images",
        help="searches the pictures of the courses by a text or an image, or asks with one (POST /consultas/images)",
    )
    parser.add_argument("text", nargs="?", default="", help="what to search, in quotes; with --image, the question")
    parser.add_argument("--image", metavar="FILE", help="an image (png, jpg, webp): the pictures like it, or --ask")
    parser.add_argument("--ask", action="store_true", help="with --image: what the official documents say of it")
    parser.add_argument(
        "--strategy",
        choices=STRATEGIES,
        default="direct",
        help="direct: SigLIP 2's shared space (default); bridge: through the text",
    )
    parser.add_argument("--k", type=int, help="how many pictures (or, with --ask, chunks)")
    parser.add_argument("--chat", help="with --ask: the id of a chat to go on with")
    parser.add_argument("--url", default=default_url, help=f"where the server is (default {default_url})")
    parser.add_argument("--sources", action="store_true", help="with --ask: also show the text of each source")
    parser.add_argument(
        "--timeout", type=float, default=IMAGES_TIMEOUT, help=f"seconds to wait (default {IMAGES_TIMEOUT:.0f})"
    )
    parser.set_defaults(function=images)
