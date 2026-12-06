"""The real multimodal model (feature 064, SigLIP 2): texts and images in one space of 768 dimensions, normalized, and
a text closer to the picture it describes. Skipped without the `images` extra or without the model in .cache/imagenes
(it is never downloaded here: the first run or query does it)."""

import io
import math

import pytest

from imagenes.adapters import SiglipEncoder
from imagenes.config import DIMENSIONS
from imagenes.models import ImageError

pytestmark = pytest.mark.images


@pytest.fixture(scope="module")
def encoder() -> SiglipEncoder:
    found = SiglipEncoder()
    if not found.available():
        pytest.skip("the images extra isn't installed")
    if not found.cached():
        pytest.skip("SigLIP 2 isn't in .cache/imagenes")
    return found


def picture(shape: str, color: str) -> bytes:
    image_module = pytest.importorskip("PIL.Image")
    draw_module = pytest.importorskip("PIL.ImageDraw")
    image = image_module.new("RGB", (224, 224), "white")
    draw = draw_module.Draw(image)
    if shape == "circle":
        draw.ellipse((40, 40, 184, 184), fill=color)
    else:
        draw.rectangle((40, 40, 184, 184), fill=color)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def dot(a: list[float], b: list[float]) -> float:
    return math.fsum(x * y for x, y in zip(a, b, strict=True))


def test_texts_and_images_share_a_normalized_space(encoder: SiglipEncoder) -> None:
    [text] = encoder.texts(["un círculo rojo"])
    red, blue = encoder.images([picture("circle", "red"), picture("square", "blue")])
    assert len(text) == len(red) == DIMENSIONS
    assert math.isclose(dot(red, red), 1.0, rel_tol=1e-3)
    assert dot(text, red) > dot(text, blue)


def test_what_is_not_an_image_fails_alone(encoder: SiglipEncoder) -> None:
    with pytest.raises(ImageError):
        encoder.images([b"no es una imagen"])
