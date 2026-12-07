"""What a question asks about documents (feature 066), without I/O: a list of the documents with little text under each
title («dame todos los documentos que solo tengan títulos y un par o menos de renglones»), those with the same
structure as a document («los que tengan la misma estructura»), whether it asks for the documents like one («¿hay
documentos parecidos?»), and which documents of the corpus it names by their PIAA or their file («muéstrame el PIAA
014352», «el documento de ética profesional»). Spanish, as the questions are; plain rules, no LLM: exact and fast."""

import re
from collections.abc import Sequence

from consultas.config import (
    DOCUMENT_CUES,
    MAX_NAMED_DOCUMENTS,
    NAME_COVERAGE,
    SIMILAR_CUES,
    SPARSE_LINES,
)
from consultas.models import DocumentOutline

from .courses import fold
from .similarity import file_name

_NUMBERS = {
    "ningun": 0,
    "ninguno": 0,
    "ninguna": 0,
    "cero": 0,
    "un": 1,
    "una": 1,
    "uno": 1,
    "un par": 2,
    "par": 2,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
}
_AMOUNT = "|".join(sorted((re.escape(n) for n in _NUMBERS), key=len, reverse=True))
# "un par o menos de renglones", "2 líneas", "máximo tres renglones", "ningún renglón"
_LINES = re.compile(rf"\b(\d+|{_AMOUNT})\s+(?:o\s+menos\s+)?(?:de\s+)?(?:renglon|linea|parrafo)", re.IGNORECASE)
_TEXT_UNIT = re.compile(r"\b(renglon|renglones|linea|lineas|parrafo|parrafos)\b")
_ONLY_TITLES = re.compile(r"\bsolo\s+(?:\w+\s+){0,2}titulos\b|\bsin\s+contenido\b|\ben\s+blanco\b|\bvacios\b")
_SAME_STRUCTURE = re.compile(
    r"\b(?:misma|igual|identica|similar|parecida|esa|esta)\s+estructura\b|\bestructura\s+(?:similar|parecida|igual)\b"
)
_PIAA_CODE = re.compile(r"\b(\d{6})\b")
_ACTIVITY_CODE = re.compile(r"\b([a-z]\d[a-z]\d{4})\b")  # G5H0167, as the files of the corpus are named
_EXTENSION = re.compile(r"\.\w{2,4}$")
_CAMEL = re.compile(r"(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])")  # BasesDatosRelacionales → Bases Datos Relacionales
_WORD = re.compile(r"[a-z]+")
# «dame el pia de...», «muéstrame el documento...», «cuál es el plan de...»: a request to see a document (066)
_SHOW = re.compile(
    r"^(?:dame|muestrame|muestra|mostrar|ver|abre|abrir|ensename|quiero ver|cual es|donde esta|busca|buscame)\s+"
    r"(?:(?:el|la|los|las|un|una|mi)\s+)?(?:pia|pias|piaa|piaas|documento|documentos|archivo|archivos|plan|planes)\b"
)
_SMALL = frozenset({"de", "del", "la", "las", "el", "los", "y", "en", "para", "por", "con", "un", "una", "al", "a"})
UNASSIGNED = "000000"  # a document without PIAA: its code names nothing


def _plain(text: str) -> str:
    return " ".join(fold(text).split())


def sparse_lines(question: str) -> int | None:
    """The lines of text under each title a list of documents allows («un par o menos de renglones» → 2; «solo
    títulos» → 0); None if the question doesn't ask for documents with little text."""
    plain = _plain(question)
    if "document" not in plain and "piaa" not in plain:
        return None
    if not _TEXT_UNIT.search(plain) and not _ONLY_TITLES.search(plain):
        return None
    amount = _LINES.search(plain)
    if amount:
        said = amount.group(1)
        return int(said) if said.isdigit() else _NUMBERS[said]
    return SPARSE_LINES if _TEXT_UNIT.search(plain) else 0


def same_structure(question: str) -> bool:
    """Whether the question asks for every document with the same structure as one («la misma estructura»)."""
    return bool(_SAME_STRUCTURE.search(_plain(question)))


def wants_similar(question: str) -> bool:
    """Whether the question asks which documents are like one («¿hay documentos parecidos?»)."""
    plain = _plain(question)
    return any(cue in plain for cue in SIMILAR_CUES)


def _root(word: str) -> str:
    """A rough root, so «base» and «bases», «datos» and «dato» are the same word."""
    if word.endswith("es") and len(word) > 4:
        word = word[:-2]
    elif word.endswith("s") and len(word) > 3:
        word = word[:-1]
    return word[:-1] if len(word) > 3 and word[-1] in "aeo" else word


def _roots(text: str) -> set[str]:
    """The roots of the words of a text that tell something (not «de», «la»..., nor codes like «9924g8f» or «v2»)."""
    found = _WORD.findall(fold(_CAMEL.sub(" ", text)).replace("_", " "))
    return {_root(w) for w in found if (len(w) > 2 or w == "no") and w not in _SMALL and w not in DOCUMENT_CUES}


def _name_words(outline: DocumentOutline) -> set[str]:
    """The words that name a document: its file's name without the upload date, or else its course."""
    words = _roots(re.sub(r"[A-Za-z0-9]*\d[A-Za-z0-9]*", " ", _EXTENSION.sub("", file_name(outline.origin))))
    return words or _roots(outline.name or "")


def shows_only(question: str) -> bool:
    """Whether the question only asks to see a document («dame el pia de...», «cuál es el pia de...»): it is shown,
    without the LLM; «¿de qué trata el pia de...?» is answered from it."""
    return bool(_SHOW.match(_plain(question).lstrip("¿¡ ")))


def mentions_document(question: str) -> bool:
    """Whether the question may name a document of the corpus: a PIAA code, a course code or a word like
    «documento» (only then are every document's titles read from data)."""
    plain = _plain(question)
    codes = {c for c in _PIAA_CODE.findall(plain) if c != UNASSIGNED}
    return bool(codes or _ACTIVITY_CODE.search(plain) or DOCUMENT_CUES & set(plain.split()))


def named_documents(question: str, outlines: Sequence[DocumentOutline]) -> list[DocumentOutline]:
    """The documents of the corpus the question names: by their PIAA code («014352», every version of it), by the
    course code of their file («G5H0167») or by the words of their file's name, if the question speaks of a document
    («documento», «archivo», «PIAA», «muéstrame»...); [] if it names none. Every version, the newest first."""
    plain = _plain(question)
    codes = {c for c in _PIAA_CODE.findall(plain) if c != UNASSIGNED}
    if codes:
        return _newest([o for o in outlines if o.code in codes])
    activity = set(_ACTIVITY_CODE.findall(plain))
    if activity:
        return _newest([o for o in outlines if any(a in fold(file_name(o.origin)) for a in activity)])
    if not DOCUMENT_CUES & set(plain.split()):
        return []
    asked = _roots(question)
    best: list[DocumentOutline] = []
    best_score = (0, 0.0)
    for outline in outlines:
        name = _name_words(outline)
        if not name:
            continue
        matched = len(name & asked)
        if matched < min(2, len(name)) or matched / len(name) < NAME_COVERAGE:
            continue
        score = (matched, round(matched / len(name), 3))  # more of the question's words, then fewer extra ones
        if score > best_score:
            best, best_score = [outline], score
        elif score == best_score:
            best.append(outline)
    return _newest(best)


def _newest(found: Sequence[DocumentOutline]) -> list[DocumentOutline]:
    """The newest first: the corpus's paths start with the year, the month and the week of the upload."""
    return sorted(found, key=lambda o: (o.origin or "", o.sha256), reverse=True)[:MAX_NAMED_DOCUMENTS]
