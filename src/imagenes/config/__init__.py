"""Values of the imagenes module and the location of data, the only module it talks to."""

from common.config import DATA_PATH, MAX_PER_PAGE

from .settings import (
    DESCRIPTION_EXTENSION,
    DIMENSIONS,
    EMBEDDING_BATCH,
    IMAGE_TYPES,
    IMAGE_VERSION,
    IMAGES_FOLDER,
    MAX_DESCRIPTION,
    MAX_IMAGE_BYTES,
    MAX_IMAGES,
    MAX_TEXT,
    MAX_TEXTS,
    MAX_WAITING,
    MODEL,
    MODEL_CACHE,
    README,
    README_TEXT,
    RUN_TIMEOUT,
    TEXT_TOKENS,
)

__all__ = [
    "DATA_PATH",
    "DESCRIPTION_EXTENSION",
    "DIMENSIONS",
    "EMBEDDING_BATCH",
    "IMAGES_FOLDER",
    "IMAGE_TYPES",
    "IMAGE_VERSION",
    "MAX_DESCRIPTION",
    "MAX_IMAGES",
    "MAX_IMAGE_BYTES",
    "MAX_PER_PAGE",
    "MAX_TEXT",
    "MAX_TEXTS",
    "MAX_WAITING",
    "MODEL",
    "MODEL_CACHE",
    "README",
    "README_TEXT",
    "RUN_TIMEOUT",
    "TEXT_TOKENS",
]
