"""ImageSearcher (feature 064): text → pictures, image → pictures and image → answer, by `direct` (the space SigLIP 2
shares between texts and images) and by `bridge` (through the text). imagenes, data, embeddings and llm are
FakeModules behind an httpx.MockTransport."""

import base64

import pytest
from consultas_fakes import DESCRIPTION, PICTURE_INDEX, FakeModules, Row, hit, picture

from consultas.config import IMAGE_QUESTION, MAX_IMAGE_BYTES
from consultas.domain import Asker, ImageSearcher, bridged, checked_image, in_order, similar_to
from consultas.models import (
    Attachment,
    ImageHit,
    ImagenesDown,
    ImageQuery,
    ImageQuestion,
    ImageStrategy,
    InvalidQuestion,
    NoVisionModel,
    Source,
)

A, B, C = "a" * 64, "b" * 64, "c" * 64
IMAGE = Attachment("foto.png", "image/png", b"\x89PNG foto")
BRIDGE = ImageStrategy.BRIDGE


def searcher(fake: FakeModules) -> ImageSearcher:
    modules = fake.modules()
    asker = Asker(
        modules.vectors,
        modules.retriever,
        modules.generator,
        modules.chats,
        modules.config,
        modules.previewer,
        modules.vision,
    )
    return ImageSearcher(asker, modules.images, modules.finder)


def bodies(fake: FakeModules, path: str) -> list[dict[str, object]]:
    return [body for _, p, body in fake.requests if p == path and isinstance(body, dict)]


def source(sha256: str, score: float) -> Source:
    return Source(f"{sha256[0]}:{score}", score, "t", [], [], sha256, None, None)


def image_hit(id: str, sha256s: tuple[str, ...], name: str | None = None) -> ImageHit:
    return ImageHit(id, None, name or id, None, None, None, [], [], list(sha256s))


# the rules


def test_the_bridge_orders_the_pictures_by_the_best_chunk_of_their_documents() -> None:
    sources = [source(B, 0.9), source(A, 0.8), source(B, 0.7), source(C, 0.6)]
    candidates = [image_hit("x", (A,)), image_hit("y", (B, C)), image_hit("z", (C,)), image_hit("w", ("d" * 64,))]
    found = bridged(candidates, sources, 3)
    assert [(h.id, h.score) for h in found] == [("y", 0.9), ("x", 0.8), ("z", 0.6)]


def test_the_documents_keep_the_order_they_first_appear_in() -> None:
    assert in_order([[B, A], [A, C], [B]]) == [B, A, C]


def test_the_neighbours_are_told_by_their_description_and_courses() -> None:
    neighbours = [
        ImageHit("1", 0.9, "k.png", None, None, "ciclo   de krebs", [], ["BIOQUÍMICA"], []),
        ImageHit("2", 0.8, "m.png", None, None, None, [], [], []),
    ]
    assert similar_to(neighbours) == "La imagen se parece a: ciclo de krebs (BIOQUÍMICA); m.png."


@pytest.mark.parametrize(
    "image",
    [
        Attachment("vacia.png", "image/png", b""),
        Attachment("grande.png", "image/png", b"x" * (MAX_IMAGE_BYTES + 1)),
        Attachment("plan.pdf", "application/pdf", b"%PDF"),
        Attachment("nada.xyz", "application/octet-stream", b"x"),
    ],
)
def test_only_an_image_within_its_limit_can_ask(image: Attachment) -> None:
    with pytest.raises(InvalidQuestion):
        checked_image(image)


# text → pictures


def test_direct_a_text_finds_the_closest_pictures_in_the_shared_space() -> None:
    fake = FakeModules(pictures=[picture("p1", 0.8), picture("p2", 0.6)])
    found = searcher(fake).search(ImageQuery("mitocondria", k=1))
    assert (found.query, found.strategy, found.model, [h.id for h in found.images]) == (
        "text",
        "direct",
        "siglip",
        ["p1"],
    )
    assert bodies(fake, "/imagenes/vectors") == [{"texts": ["mitocondria"]}]
    [search] = bodies(fake, "/data/images/search")
    assert (search["index"], search["vector"], search["k"], "sha256s" in search) == (
        PICTURE_INDEX,
        [0.0, 1.0],
        1,
        False,
    )


def test_direct_a_text_that_names_a_course_searches_only_its_pictures() -> None:
    course: Row = {"sha256": B, "name": "BIOLOGÍA CELULAR", "activity_code": "0200100", "score": 5.0}
    other = picture("otra", 0.9, ("FISICA",), (C,))
    fake = FakeModules(pictures=[other, picture("p1", 0.5)], courses=[course])
    found = searcher(fake).search(ImageQuery("mitocondria en biología celular"))
    assert ([h.id for h in found.images], [c.sha256 for c in found.courses]) == (["p1"], [B])
    assert bodies(fake, "/data/images/search")[0]["sha256s"] == [B]


def test_direct_a_named_course_without_pictures_searches_them_all() -> None:
    course: Row = {"sha256": A, "name": "BIOLOGÍA CELULAR", "activity_code": None, "score": 5.0}
    fake = FakeModules(pictures=[picture("p1", 0.5, sha256s=(B,))], courses=[course])
    found = searcher(fake).search(ImageQuery("biología celular"))
    assert ([h.id for h in found.images], found.courses) == (["p1"], [])


def test_bridge_a_text_finds_chunks_and_the_pictures_of_their_courses() -> None:
    fake = FakeModules(
        hits=[hit("f1", 0.9)],  # its document is A
        pictures=[picture("de_a", 0.1, sha256s=(A,)), picture("de_b", 0.99, sha256s=(B,))],
    )
    found = searcher(fake).search(ImageQuery("mitocondria", strategy=BRIDGE))
    assert ([(h.id, h.score) for h in found.images], found.model) == ([("de_a", 0.9)], None)
    assert [s.id for s in found.sources] == ["f1"]
    assert not bodies(fake, "/imagenes/vectors")  # the bridge never uses SigLIP


def test_without_pictures_embedded_a_search_finds_nothing() -> None:
    assert searcher(FakeModules()).search(ImageQuery("algo")).images == []


# image → pictures


def test_direct_an_image_finds_the_closest_pictures() -> None:
    fake = FakeModules(pictures=[picture("p1", 0.7)])
    found = searcher(fake).search(ImageQuery(image=IMAGE))
    assert (found.query, [h.id for h in found.images]) == ("image", ["p1"])
    assert bodies(fake, "/imagenes/vectors") == [{"images": [base64.b64encode(IMAGE.content).decode()]}]


def test_bridge_an_image_is_described_and_searched_as_text() -> None:
    fake = FakeModules(hits=[hit("f1", 0.9)], pictures=[picture("de_a", sha256s=(A,))])
    found = searcher(fake).search(ImageQuery(image=IMAGE, strategy=BRIDGE))
    assert (found.description, [h.id for h in found.images]) == (DESCRIPTION, ["de_a"])


def test_bridge_an_image_without_a_vision_model_says_so() -> None:
    fake = FakeModules(models=[{"name": "qwen", "context": 1, "vision": False, "installed": True, "default": True}])
    with pytest.raises(NoVisionModel):
        searcher(fake).search(ImageQuery(image=IMAGE, strategy=BRIDGE))


@pytest.mark.parametrize(
    "query",
    [ImageQuery(), ImageQuery("  "), ImageQuery("texto", IMAGE), ImageQuery("texto", k=0), ImageQuery("t", k=51)],
)
def test_a_search_needs_a_text_or_an_image_and_a_k_in_range(query: ImageQuery) -> None:
    with pytest.raises(InvalidQuestion):
        searcher(FakeModules()).search(query)


def test_an_image_imagenes_cannot_read_is_invalid_and_imagenes_down_is_down() -> None:
    with pytest.raises(InvalidQuestion):
        searcher(FakeModules(unreadable_images=True)).search(ImageQuery(image=IMAGE))
    with pytest.raises(ImagenesDown):
        searcher(FakeModules(down={"imagenes"})).search(ImageQuery("algo"))


# image → answer


def test_direct_an_image_asks_the_documents_of_the_courses_of_its_neighbours() -> None:
    fake = FakeModules(
        hits=[hit("f1", 0.8)],
        pictures=[picture("p1", 0.9, sha256s=(B, A), description="la mitocondria"), picture("p2", 0.7, sha256s=(C,))],
    )
    found = searcher(fake).ask(ImageQuestion(IMAGE))
    assert (found.strategy, [h.id for h in found.images], found.description) == ("direct", ["p1", "p2"], None)
    assert (found.answer.answer, [s.id for s in found.answer.sources]) == (fake.reply, ["f1"])
    [search] = bodies(fake, "/data/vectors/search")
    assert search["sha256s"] == [B, A, C]
    [asked] = bodies(fake, "/embeddings/vectors")
    assert asked["texts"] == [
        f"{IMAGE_QUESTION} La imagen se parece a: la mitocondria (BIOLOGIA CELULAR); la imagen p2 (BIOLOGIA CELULAR)."
    ]
    assert any(label == "CONSULTA" for label, _ in fake.nodes)  # kept in its chat, like any question


def test_direct_an_image_with_its_question_and_no_pictures_is_an_official_question() -> None:
    fake = FakeModules(hits=[hit("f1", 0.8)])
    found = searcher(fake).ask(ImageQuestion(IMAGE, "¿qué es?"))
    assert (found.images, bodies(fake, "/embeddings/vectors")[0]["texts"]) == ([], ["¿qué es?"])
    assert "sha256s" not in bodies(fake, "/data/vectors/search")[0]


def test_bridge_an_image_is_the_attachment_of_its_question() -> None:
    fake = FakeModules(hits=[hit("f1", 0.8)], pictures=[picture("de_a", sha256s=(A,))])
    found = searcher(fake).ask(ImageQuestion(IMAGE, strategy=BRIDGE))
    assert (found.description, [h.id for h in found.images]) == (DESCRIPTION, ["de_a"])
    assert [use.name for use in found.answer.attachments] == ["foto.png"]
    assert not bodies(fake, "/imagenes/vectors")
