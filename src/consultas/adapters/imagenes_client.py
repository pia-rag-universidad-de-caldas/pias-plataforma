"""ImagenesClient: the contract of feature 064 with the imagenes module.

    POST {imagenes}/vectors {texts} | {images}   → {model, dimensions, index, property, vectors}: a vector per text or
                                                    per image (base64), in the space both share (SigLIP 2)

Network, timeout, 5xx (its model not installed or not loaded) or a route that isn't there: ImagenesDown (503); a 4xx
(what was sent isn't an image it can read): InvalidQuestion (422).
"""

import base64
from collections.abc import Sequence

import httpx

from common.http import BaseHttpClient, ErrorPolicy
from consultas.models import ImagenesDown, InvalidQuestion, MultimodalVectors

from . import mappers as to

IMAGENES_ERRORS = ErrorPolicy("imagenes", ImagenesDown, InvalidQuestion)


class ImagenesClient(BaseHttpClient):
    """`path`: imagenes' prefix in the server (/imagenes)."""

    def __init__(self, client: httpx.Client, path: str) -> None:
        super().__init__(client, path, IMAGENES_ERRORS)

    def texts(self, texts: Sequence[str]) -> MultimodalVectors:
        return self._vectors({"texts": list(texts)}, len(texts))

    def images(self, contents: Sequence[bytes]) -> MultimodalVectors:
        encoded = [base64.b64encode(content).decode("ascii") for content in contents]
        return self._vectors({"images": encoded}, len(contents))

    def _vectors(self, body: dict[str, object], count: int) -> MultimodalVectors:
        response = self._request("POST", "/vectors", body=body)
        if response is None:
            raise ImagenesDown(f"it has no {self._path}/vectors route (feature 064)")
        return to.multimodal_vectors(self._json(response), count, ImagenesDown)
