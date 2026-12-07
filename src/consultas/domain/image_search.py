"""ImageSearcher (feature 064): the queries with pictures, each one by two strategies, to compare them.

    text → pictures    direct: its vector (imagenes) → the closest pictures (data); if it names courses (feature 057),
                       only theirs
                       bridge: the chunks it finds (the Asker) → their documents → the pictures of their courses
    image → pictures   direct: its vector → the closest pictures
                       bridge: what a vision model of llm sees in it → that text, by the bridge
    image → answer     direct: the closest pictures → the documents of their courses and their descriptions → the
                       chunks of those documents → the LLM (the Asker: the question is kept in its chat)
                       bridge: the image attached to the question (feature 048): its description → chunks → the LLM

The bridge orders the pictures by the best chunk of a document of their courses, and gives them that chunk's score.
Nothing here is stored but the answer of an image (`ask`), like any question.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from consultas.config import (
    BRIDGE_CHUNKS,
    BRIDGE_IMAGES,
    DESCRIPTION_CUT,
    IMAGE_K,
    IMAGE_NEIGHBOURS,
    IMAGE_QUESTION,
    MAX_COURSE_DOCUMENTS,
    MAX_IMAGE_BYTES,
    MAX_IMAGE_K,
    SIMILAR_TO,
)
from consultas.models import (
    Attachment,
    AttachmentKind,
    ImageAnswer,
    ImageFinder,
    ImageHit,
    ImageQuery,
    ImageQuestion,
    ImageSearchResult,
    ImageStrategy,
    ImageVectors,
    InvalidQuestion,
    MultimodalVectors,
    Question,
    Source,
)

from .asker import Asker
from .attachments import kind


def checked_image(image: Attachment) -> Attachment:
    """The image that asks; InvalidQuestion if it is empty, too big or not an image (png, jpg, webp)."""
    if not image.content:
        raise InvalidQuestion(f"the image {image.name!r} is empty")
    if len(image.content) > MAX_IMAGE_BYTES:
        raise InvalidQuestion(f"an image weighs at most {MAX_IMAGE_BYTES // 2**20} MiB, not {image.name!r}")
    if kind(image) is not AttachmentKind.IMAGE:
        raise InvalidQuestion(f"{image.name!r} isn't an image")
    return image


def in_order(order: Sequence[Sequence[str]]) -> list[str]:
    """The documents of each item, once, in the order they first appear."""
    seen: dict[str, None] = {}
    for sha256s in order:
        for sha256 in sha256s:
            seen.setdefault(sha256, None)
    return list(seen)


def bridged(candidates: Sequence[ImageHit], sources: Sequence[Source], k: int) -> list[ImageHit]:
    """The pictures of the courses of the documents the chunks are from, ordered by the best chunk of one of their
    documents (`sources` comes best first), with that chunk's score; ties by name."""
    rank: dict[str, int] = {}
    for position, source in enumerate(sources):
        rank.setdefault(source.sha256, position)
    placed: list[tuple[int, str, ImageHit]] = []
    for hit in candidates:
        found = [rank[sha256] for sha256 in hit.sha256s if sha256 in rank]
        if found:
            best = min(found)
            placed.append((best, hit.name, replace(hit, score=sources[best].score)))
    placed.sort(key=lambda item: (item[0], item[1]))
    return [hit for _, _, hit in placed[:k]]


def similar_to(neighbours: Sequence[ImageHit]) -> str:
    """What the corpus pictures like an image show, for its question: their descriptions and courses."""
    parts = []
    for hit in neighbours:
        seen = " ".join((hit.description or hit.name).split())[:DESCRIPTION_CUT]
        parts.append(f"{seen} ({', '.join(hit.course_names)})" if hit.course_names else seen)
    return SIMILAR_TO.format(images="; ".join(parts))


def _one(vectors: MultimodalVectors) -> list[float]:
    return vectors.vectors[0]


def _k(k: int | None) -> int:
    wanted = k if k is not None else IMAGE_K
    if not 1 <= wanted <= MAX_IMAGE_K:
        raise InvalidQuestion(f"k must be between 1 and {MAX_IMAGE_K}")
    return wanted


@dataclass
class ImageSearcher:
    asker: Asker  # the chunks (the bridge), the courses a text names, what a vision model sees, the answer
    vectors: ImageVectors  # imagenes
    finder: ImageFinder  # data
    clock: Callable[[], float] = time.monotonic

    def search(self, query: ImageQuery) -> ImageSearchResult:
        """The pictures closest to a text or to an image, best first."""
        k = _k(query.k)
        text = (query.text or "").strip()
        if bool(text) == (query.image is not None):
            raise InvalidQuestion("search pictures by a text or by an image: exactly one of them")
        started = self.clock()
        if query.image is not None:
            image = checked_image(query.image)
            if query.strategy is ImageStrategy.DIRECT:
                vectors = self.vectors.images([image.content])
                found = self.finder.images(vectors.index, _one(vectors), k)
                return ImageSearchResult(query.strategy, "image", found, vectors.model, self._since(started))
            description = self._describe(image)
            pictures, sources = self._bridge(description, k)
            return ImageSearchResult(
                query.strategy, "image", pictures, None, self._since(started), description, sources=sources
            )
        if query.strategy is ImageStrategy.DIRECT:
            vectors = self.vectors.texts([text])
            courses = self.asker.named_courses(text)
            found = []
            if courses:  # only the pictures of the courses it names; if they have none, every picture
                found = self.finder.images(vectors.index, _one(vectors), k, [c.sha256 for c in courses])
            if not found:
                courses = []
                found = self.finder.images(vectors.index, _one(vectors), k)
            return ImageSearchResult(
                query.strategy, "text", found, vectors.model, self._since(started), courses=courses
            )
        pictures, sources = self._bridge(text, k)
        return ImageSearchResult(query.strategy, "text", pictures, None, self._since(started), sources=sources)

    def ask(self, question: ImageQuestion) -> ImageAnswer:
        """What the official documents say of what the image shows; the question is kept in its chat."""
        image = checked_image(question.image)
        text = question.text.strip()
        if question.strategy is ImageStrategy.DIRECT:
            vectors = self.vectors.images([image.content])
            neighbours = self.finder.images(vectors.index, _one(vectors), IMAGE_NEIGHBOURS)
            asked = text or IMAGE_QUESTION
            if neighbours:
                asked = f"{asked} {similar_to(neighbours)}"
            sha256s = in_order([hit.sha256s for hit in neighbours])[:MAX_COURSE_DOCUMENTS]
            answer = self.asker.ask(Question(asked, question.k, question.chat, question.llm, documents=tuple(sha256s)))
            return ImageAnswer(question.strategy, answer, neighbours, None)
        answer = self.asker.ask(Question(text, question.k, question.chat, question.llm, attachments=(image,)))
        described = next((use.description for use in answer.attachments if use.description), None)
        return ImageAnswer(question.strategy, answer, self._pictures(answer.sources, IMAGE_K), described)

    def _describe(self, image: Attachment) -> str:
        """What a vision model of llm sees in the image (NoVisionModel without one)."""
        prepared = self.asker.prepare((image,))
        return next((item.description for item in prepared.items if item.description), "")

    def _bridge(self, text: str, k: int) -> tuple[list[ImageHit], list[Source]]:
        sources = self.asker.search(text, BRIDGE_CHUNKS).sources
        return self._pictures(sources, k), sources

    def _pictures(self, sources: Sequence[Source], k: int) -> list[ImageHit]:
        """The pictures of the courses of the documents of the chunks, in the bridge's order."""
        sha256s = in_order([[s.sha256] for s in sources])[:MAX_COURSE_DOCUMENTS]
        if not sha256s:
            return []
        return bridged(self.finder.images_of(sha256s, BRIDGE_IMAGES), sources, k)

    def _since(self, started: float) -> float:
        return round(self.clock() - started, 3)
