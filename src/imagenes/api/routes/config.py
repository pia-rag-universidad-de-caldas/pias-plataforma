"""GET /config: the model and the limits a run and POST /vectors use. Fixed (config/settings.py): nothing is chosen
per request."""

from fastapi import APIRouter

from imagenes.api.dependencies import Disk
from imagenes.api.schemas import ConfigView
from imagenes.config import DIMENSIONS, IMAGE_TYPES, MAX_IMAGE_BYTES, MODEL, TEXT_TOKENS
from imagenes.domain import image_index

router = APIRouter(tags=["config"])


@router.get("/config")
def config(folders: Disk) -> ConfigView:
    index = image_index()
    return ConfigView(
        model=MODEL,
        dimensions=DIMENSIONS,
        text_tokens=TEXT_TOKENS,
        index=index.name,
        property=index.property,
        folder=folders.root(),
        types=sorted(IMAGE_TYPES),
        max_image_bytes=MAX_IMAGE_BYTES,
    )
