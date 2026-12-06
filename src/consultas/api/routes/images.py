"""POST /images/search and POST /images/ask (feature 064): text → pictures, image → pictures and image → answer.

Each one by two strategies, to compare them: `direct` in the space SigLIP 2 shares between texts and images (imagenes
turns them into vectors, data finds the closest pictures); `bridge` through the text (the chunks a text finds, or what a
vision model of llm sees in an image).
"""

import logging

from fastapi import APIRouter

from consultas.api.bodies import attachments, llm_options
from consultas.api.dependencies import Searching
from consultas.api.responses import CONFLICT, DOWN, INVALID, NOT_FOUND, REFUSED
from consultas.api.schemas import ImageAnswerView, ImageQuestionBody, ImageSearchBody, SecondsView
from consultas.models import ImageQuery, ImageQuestion, ImageSearchResult

LOG = logging.getLogger(__name__)
router = APIRouter(prefix="/images", tags=["images"])


@router.post("/search", responses=DOWN | INVALID | REFUSED)
def search(searcher: Searching, body: ImageSearchBody) -> ImageSearchResult:
    """The pictures of the courses closest to a text or to an image, best first, each with its courses and the PIAA
    documents of those courses. `direct`: the text or the image as a vector of SigLIP 2 (POST /imagenes/vectors) and
    the closest pictures; a text that names a course (feature 057) searches only its pictures. `bridge`: a text finds
    chunks and their documents give the pictures of their courses, ordered by the best chunk; an image is described
    first by a vision model of llm (503 without one). Empty while no picture was embedded (POST /imagenes/runs)."""
    image = attachments([body.image])[0] if body.image is not None else None
    result = searcher.search(ImageQuery(body.text, image, body.strategy, body.k))
    LOG.info(
        "pictures by %s (%s): %d found in %.1f s", result.query, result.strategy, len(result.images), result.seconds
    )
    return result


@router.post("/ask", responses=DOWN | INVALID | NOT_FOUND | CONFLICT | REFUSED)
def ask(searcher: Searching, body: ImageQuestionBody) -> ImageAnswerView:
    """What the official documents say of what an image shows, citing its sources; the question is kept in its chat
    like any other. `direct`: the corpus pictures closest to it give their courses and descriptions, and only the
    chunks of the PIAA of those courses are searched (the LLM doesn't see the image). `bridge`: the image attached to
    the question (POST /ask): a vision model of llm describes it and its description searches every official chunk."""
    image = attachments([body.image])[0]
    question = ImageQuestion(image, body.question or "", body.strategy, body.k, body.chat, llm_options(body.llm))
    found = searcher.ask(question)
    answer = found.answer
    LOG.info(
        "image question %s (%s) of chat %s: %d sources, %d pictures, found=%s",
        answer.consulta,
        found.strategy,
        answer.chat,
        len(answer.sources),
        len(found.images),
        answer.found,
    )
    return ImageAnswerView(
        found.strategy,
        answer.answer,
        answer.sources,
        answer.chat,
        answer.consulta,
        answer.model,
        answer.found,
        SecondsView(answer.seconds.search, answer.seconds.answer),
        found.images,
        found.description,
        answer.attachments,
        answer.courses,
    )
