"""The names of the model's vectors: its property and its index on IMAGEN. Each name says which model and dimensions it
holds (as embeddings does since feature 055), so another model is another property and index, next to these."""

import re

from imagenes.config import DIMENSIONS, MODEL
from imagenes.models import GraphLabel, VectorIndexSpec

PROPERTY_PREFIX = "embedding_"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def vector_property(model: str = MODEL, dimensions: int = DIMENSIONS) -> str:
    """embedding_<model without its owner>_<dim>: embedding_siglip2_base_patch16_224_768."""
    return f"{PROPERTY_PREFIX}{_slug(model.rsplit('/', 1)[-1])}_{dimensions}"


def image_index(model: str = MODEL, dimensions: int = DIMENSIONS) -> VectorIndexSpec:
    """vec_imagen_<model>_<dim> on IMAGEN.embedding_<model>_<dim>."""
    property = vector_property(model, dimensions)
    name = f"vec_{_slug(GraphLabel.IMAGEN.value)}_{property.removeprefix(PROPERTY_PREFIX)}"
    return VectorIndexSpec(name, GraphLabel.IMAGEN.value, property, dimensions)
