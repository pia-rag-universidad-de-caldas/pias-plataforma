"""POST /similar (feature 065): the official documents most similar to a document, or to the picture of one."""

import logging

from fastapi import APIRouter

from consultas.api.bodies import attachment
from consultas.api.dependencies import Similar
from consultas.api.responses import DOWN, INVALID, REFUSED
from consultas.api.schemas import NewSimilar
from consultas.models import SimilarRequest, SimilarResult

LOG = logging.getLogger(__name__)
router = APIRouter(tags=["similar"])


@router.post("/similar", responses=DOWN | INVALID | REFUSED)
def similar(finder: Similar, body: NewSimilar) -> SimilarResult:
    """The official documents most similar to `file`, best first by `order`: by **content** (each piece of the file,
    embedded with the active model, against the chunks: the mean over the pieces of the best cosine of each
    document), by **structure** (its titles against each document's, normalized and in order) and **combined**
    (0.7 · content + 0.3 · structure). A document (pdf, docx, doc) or a photo or scan of one (png, jpg, jpeg, webp,
    tiff, bmp), read by POST /parsing/preview (a picture with OCR). A picture that isn't of a document (too little
    text read) is 422. Nothing is stored: neither the file nor the search."""
    result = finder.find(SimilarRequest(attachment(body.file), body.k, body.order))
    LOG.info(
        "similar to a %s of %d characters: %d documents, %.1f s reading, %.1f s searching",
        result.file.kind.value,
        result.file.characters,
        len(result.documents),
        result.seconds.read,
        result.seconds.search,
    )
    return result
