"""data's nodes and rows as imagenes' values: the only place where the names stored in Spanish become models. A value
of an unexpected type is read as missing."""

import base64
import binascii
from collections.abc import Mapping

from common.http import Json
from imagenes.models import CourseRow, StoredImage


def text(raw: Mapping[str, Json], key: str) -> str | None:
    value = raw.get(key)
    return value if isinstance(value, str) else None


def course_row(raw: Json) -> CourseRow | None:
    """A row of GET /data/documents/courses; None if it lacks its name, PIAA or sha256."""
    if not isinstance(raw, Mapping):
        return None
    name, piaa, sha256 = text(raw, "name"), text(raw, "piaa"), text(raw, "sha256")
    if not name or not piaa or not sha256:
        return None
    return CourseRow(name, text(raw, "activity_code"), piaa, sha256)


def stored_image(id: str, raw: Mapping[str, Json]) -> StoredImage:
    return StoredImage(id, text(raw, "huella_imagen"))


def content(raw: Mapping[str, Json]) -> tuple[str, bytes] | None:
    """(mime, bytes) of an IMAGEN; None if its content isn't base64."""
    encoded = text(raw, "contenido")
    if encoded is None:
        return None
    try:
        decoded = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return None
    return text(raw, "mime") or "application/octet-stream", decoded
