"""`prueba-chunking evaluate-images CASOS.json` (feature 064): Recall@k and MRR of the two strategies of the searches
of pictures (`direct`, SigLIP 2's shared space; `bridge`, through the text), over a file of cases, against a server
that already runs.

The file is a list of cases (or {"k": 5, "cases": [...]}); each one is a text or an image (its path, relative to the
file) and the courses whose pictures are right for it, by their name or their folder:

    [
      {"text": "ciclo de Krebs", "expected": ["BIOQUÍMICA"]},
      {"image": "fotos/microscopio.jpg", "expected": ["BIOLOGIA_CELULAR", "MICROBIOLOGÍA"]}
    ]

A picture is right if it illustrates one of those courses. Recall@k: the share of cases with a right picture among
the first k; MRR: the mean of 1/rank of the first right one (0 if none is among the first k). A case that fails (a
module down: the bridge with an image needs a vision model in llm) is counted apart, not as a miss.
"""

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO

import httpx

from common.config import CONSULTAS_PATH
from imagenes.domain import fold

from .ask import AttachmentError, ClientFactory, Json, _client, _detail, attachment
from .images import STRATEGIES

EVALUATION_TIMEOUT = 600.0
K = 5
MAX_K = 50

OK, FAILED, NO_SERVER = 0, 1, 2


class CasesError(Exception):
    """The file of cases can't be read or isn't what it should be."""


class NoServer(Exception):
    """Nothing answers at --url."""


@dataclass(frozen=True)
class Case:
    text: str | None
    image: str | None  # its absolute path
    expected: frozenset[str]  # folded courses

    @property
    def label(self) -> str:
        return f'texto "{self.text}"' if self.text is not None else f"imagen {Path(self.image or '').name}"


@dataclass
class Score:
    """What a strategy got over the cases."""

    strategy: str
    k: int
    ranks: list[int | None] = field(default_factory=list)  # of each case answered: of its first right picture
    errors: int = 0

    @property
    def answered(self) -> int:
        return len(self.ranks)

    @property
    def recall(self) -> float:
        return sum(1 for r in self.ranks if r is not None) / self.answered if self.ranks else 0.0

    @property
    def mrr(self) -> float:
        return sum(1 / r for r in self.ranks if r is not None) / self.answered if self.ranks else 0.0


def _case(raw: Json, folder: Path, number: int) -> Case:
    if not isinstance(raw, Mapping):
        raise CasesError(f"el caso {number} no es un objeto")
    text, image, expected = raw.get("text"), raw.get("image"), raw.get("expected")
    if bool(isinstance(text, str) and text.strip()) == isinstance(image, str):
        raise CasesError(f'el caso {number} necesita "text" o "image": exactamente uno')
    if isinstance(expected, str):
        expected = [expected]
    if not isinstance(expected, list) or not expected or not all(isinstance(e, str) for e in expected):
        raise CasesError(f'el caso {number} necesita "expected": las materias cuyas imágenes son correctas')
    courses = frozenset(fold(e) for e in expected if fold(e))
    if not courses:
        raise CasesError(f'el caso {number}: "expected" no nombra ninguna materia')
    if isinstance(image, str):
        return Case(None, str((folder / image).resolve()), courses)
    return Case(str(text).strip(), None, courses)


def read_cases(path: str) -> tuple[list[Case], int | None]:
    """The cases of the file and its k, if it says one; CasesError if it can't be read."""
    file = Path(path)
    try:
        raw: Json = json.loads(file.read_text(encoding="utf-8"))
    except OSError as error:
        raise CasesError(f"No se puede leer {path}: {error.strerror or error}") from error
    except ValueError as error:
        raise CasesError(f"{path} no es JSON: {error}") from error
    k = None
    if isinstance(raw, Mapping):
        found_k = raw.get("k")
        k = found_k if isinstance(found_k, int) and not isinstance(found_k, bool) else None
        raw = raw.get("cases")
    if not isinstance(raw, list) or not raw:
        raise CasesError(f'{path} no tiene casos: una lista, o un objeto con "cases"')
    folder = file.resolve().parent
    return [_case(item, folder, number) for number, item in enumerate(raw, 1)], k


def rank(hits: Json, expected: frozenset[str]) -> int | None:
    """The position (from 1) of the first picture of one of the expected courses; None if there is none."""
    for position, hit in enumerate(hits if isinstance(hits, list) else [], 1):
        if not isinstance(hit, Mapping):
            continue
        courses = hit.get("courses")
        names = hit.get("course_names")
        found = {fold(str(c)) for c in courses} if isinstance(courses, list) else set()
        found |= {fold(str(n)) for n in names} if isinstance(names, list) else set()
        if found & expected:
            return position
    return None


def search(http: httpx.Client, case: Case, strategy: str, k: int) -> Json | str:
    """The pictures found, or why the case failed; NoServer if nothing answers."""
    sent: dict[str, object] = {"strategy": strategy, "k": k}
    if case.image is not None:
        try:
            sent["image"] = attachment(case.image)
        except AttachmentError as error:
            return str(error)
    else:
        sent["text"] = case.text
    try:
        response = http.post(f"{CONSULTAS_PATH}/images/search", json=sent)
    except httpx.TimeoutException:
        return "no respondió a tiempo"
    except httpx.HTTPError as error:
        raise NoServer(str(error)) from error
    if not response.is_success:
        return f"{response.status_code}: {_detail(response)}"
    try:
        found: Json = response.json()
    except ValueError:
        return "respondió algo que no es JSON"
    return found.get("images") if isinstance(found, Mapping) else "respondió algo que no se esperaba"


def evaluate(http: httpx.Client, cases: Sequence[Case], strategies: Sequence[str], k: int, out: TextIO) -> list[Score]:
    """Each case by each strategy, a line per case."""
    scores = [Score(strategy, k) for strategy in strategies]
    width = max(len(case.label) for case in cases) + 4
    print(f"{'Caso':<{width}}" + "".join(f"{s:<12}" for s in strategies), file=out)
    for number, case in enumerate(cases, 1):
        cells: list[str] = []
        failures: list[str] = []
        for score in scores:
            found = search(http, case, score.strategy, k)
            if isinstance(found, str):
                score.errors += 1
                cells.append("error")
                failures.append(f"{score.strategy}: {found}")
                continue
            position = rank(found, case.expected)
            score.ranks.append(position)
            cells.append(str(position) if position is not None else "—")
        print(f"{f'{number}. {case.label}':<{width}}" + "".join(f"{c:<12}" for c in cells), file=out)
        for failure in failures:
            print(f"    {failure[:300]}", file=out)
    return scores


def summary(scores: Sequence[Score], out: TextIO) -> None:
    k = scores[0].k if scores else K
    print(file=out)
    print(f"{'Estrategia':<12}{'Respondidos':<13}{'Errores':<9}{f'Recall@{k}':<11}MRR", file=out)
    for s in scores:
        print(f"{s.strategy:<12}{s.answered:<13}{s.errors:<9}{s.recall:<11.3f}{s.mrr:.3f}", file=out)


def report(scores: Sequence[Score], cases: Sequence[Case]) -> dict[str, object]:
    """What --output writes."""
    return {
        "k": scores[0].k if scores else K,
        "cases": [case.label for case in cases],
        "strategies": {
            s.strategy: {
                "answered": s.answered,
                "errors": s.errors,
                "recall": round(s.recall, 4),
                "mrr": round(s.mrr, 4),
                "ranks": s.ranks,
            }
            for s in scores
        },
    }


def evaluate_images(
    args: argparse.Namespace,
    client: ClientFactory = _client,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """0 with the results; 1 if the file of cases is wrong; 2 if there is no server at --url."""
    out, err = out or sys.stdout, err or sys.stderr
    try:
        cases, file_k = read_cases(args.cases)
    except CasesError as error:
        print(error, file=err)
        return FAILED
    k = args.k or file_k or K
    if not 1 <= k <= MAX_K:
        print(f"k va de 1 a {MAX_K}, no {k}.", file=err)
        return FAILED
    strategies = args.strategy or list(STRATEGIES)
    try:
        with client(args.url, args.timeout) as http:
            scores = evaluate(http, cases, strategies, k, out)
    except NoServer as error:
        print(
            f"No hay un servidor en {args.url} ({error}). Levántalo con `prueba-chunking serve` (o la consola) "
            "o di dónde está con --url.",
            file=err,
        )
        return NO_SERVER
    summary(scores, out)
    if args.output:
        try:
            Path(args.output).write_text(json.dumps(report(scores, cases), ensure_ascii=False, indent=2), "utf-8")
        except OSError as error:
            print(f"No se pudo escribir {args.output}: {error.strerror or error}", file=err)
            return FAILED
        print(f"\nResultados en {args.output}", file=out)
    return OK


def add_parser(sub: "argparse._SubParsersAction[argparse.ArgumentParser]", default_url: str) -> None:
    parser = sub.add_parser(
        "evaluate-images",
        help="Recall@k and MRR of the searches of pictures (direct and bridge) over a file of cases",
    )
    parser.add_argument("cases", help="the JSON file of cases (see data/imagenes/casos.ejemplo.json)")
    parser.add_argument("--k", type=int, help=f"pictures read per case (default: the file's, or {K})")
    parser.add_argument(
        "--strategy", action="append", choices=STRATEGIES, help="only this strategy (repeatable; default both)"
    )
    parser.add_argument("--output", metavar="FILE", help="also write the results as JSON")
    parser.add_argument("--url", default=default_url, help=f"where the server is (default {default_url})")
    parser.add_argument(
        "--timeout",
        type=float,
        default=EVALUATION_TIMEOUT,
        help=f"seconds to wait per query (default {EVALUATION_TIMEOUT:.0f})",
    )
    parser.set_defaults(function=evaluate_images)
