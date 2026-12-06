"""The names of the courses and of the pictures, without I/O.

A course is its name folded: uppercase, without accents and every other sign a `_`. "BIOQUÍMICA" and "BIOQUIMICA"
(two programs write it differently) are one course, BIOQUIMICA: the id of its ASIGNATURA and the name of its folder.
A folder made by hand ("Bioquímica") folds to the same course. A picture without a .txt is described by its file's
name made words: ciclo_de_krebs.png → "ciclo de krebs"."""

import re
import unicodedata

from imagenes.config import IMAGE_TYPES, MAX_DESCRIPTION

_SIGNS = re.compile(r"[^A-Z0-9]+")
_SEPARATORS = re.compile(r"[\s_\-.]+")


def fold(text: str) -> str:
    """BIOQUÍMICA → BIOQUIMICA; "Álgebra lineal" → ALGEBRA_LINEAL; "SEMINARIO: HEGEL" → SEMINARIO_HEGEL. Empty if the
    text has no letter nor digit."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text.upper()) if not unicodedata.combining(c))
    return _SIGNS.sub("_", plain).strip("_")


def extension(name: str) -> str:
    """`.png`, lowercase; empty without one."""
    return "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""


def mime(name: str) -> str | None:
    """The MIME type of a picture by its extension; None if it isn't a type that is read."""
    return IMAGE_TYPES.get(extension(name))


def described(name: str, text: str | None = None) -> str:
    """The description of a picture: its .txt (`text`, its spaces collapsed) or, without one, its file's name made
    words. At most MAX_DESCRIPTION characters."""
    found = " ".join((text or "").split())
    if not found:
        stem = name[: -len(extension(name))] if extension(name) else name
        found = " ".join(word for word in _SEPARATORS.split(stem) if word)
    return found[:MAX_DESCRIPTION]
