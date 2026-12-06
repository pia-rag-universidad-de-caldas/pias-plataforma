"""POST /vectors: texts or pictures → vectors of the multimodal model, in the same space (feature 064). The search is
consultas' (its own question, embedded here, then data's POST /data/images/search): the answer names the index of
the model, so whoever searches uses the index of the same model that embedded the question."""

import base64
import binascii

from fastapi import APIRouter, HTTPException, status

from imagenes.adapters import MISSING
from imagenes.api.dependencies import Encoding
from imagenes.api.responses import DOWN, INVALID
from imagenes.api.schemas import MultimodalVectors, NewVectors
from imagenes.config import DIMENSIONS, MAX_IMAGE_BYTES, MODEL
from imagenes.domain import image_index
from imagenes.models import ImageError

router = APIRouter(tags=["vectors"])


def _decoded(images: list[str]) -> list[bytes]:
    found: list[bytes] = []
    for number, encoded in enumerate(images, 1):
        try:
            content = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"image {number} isn't base64") from error
        if len(content) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"image {number} weighs more than {MAX_IMAGE_BYTES // 2**20} MiB"
            )
        found.append(content)
    return found


@router.post("/vectors", responses=DOWN | INVALID)
def vectors(encoder: Encoding, body: NewVectors) -> MultimodalVectors:
    """One vector per text or per picture (base64), in order, normalized: a text and a picture about the same thing
    are close. A text longer than the model reads is cut (a question isn't a document: nothing fails); a picture the
    model can't read is a 422."""
    if not encoder.available():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MISSING)
    try:
        found = encoder.texts(body.texts) if body.texts is not None else encoder.images(_decoded(body.images or []))
    except ImageError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    index = image_index()
    return MultimodalVectors(MODEL, DIMENSIONS, index.name, index.property, found)
