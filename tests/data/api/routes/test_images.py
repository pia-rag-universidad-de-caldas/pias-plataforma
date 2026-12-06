"""Routes /images (feature 064): the pictures closest to a vector and those of the courses of some documents; and
GET /documents/courses, the course of each parsed PIAA (what imagenes makes its folders from)."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import LiteralString

import pytest
from fastapi.testclient import TestClient

from data.models import GraphAdapter, GraphRow, GraphTransaction, Parameters
from data.repository.image_repository import ImageRepository

DataClient = Callable[..., TestClient]
INDEX: GraphRow = {
    "name": "vec_imagen_m_3",
    "label": "IMAGEN",
    "property": "embedding_m_3",
    "dimensions": 3,
}
HIT: GraphRow = {
    "id": "f" * 64,
    "score": 0.81,
    "name": "krebs.png",
    "file": "BIOQUIMICA/krebs.png",
    "mime": "image/png",
    "description": "ciclo de krebs",
    "courses": ["BIOQUIMICA"],
    "course_names": ["BIOQUÍMICA"],
    "sha256s": ["a" * 64, "b" * 64],
}
SEARCH = {"index": "vec_imagen_m_3", "vector": [1.0, 0.0, 0.0], "k": 5}


def test_a_search_answers_the_closest_pictures_with_their_courses(data_client: DataClient) -> None:
    answer = data_client([INDEX], [HIT]).post("/images/search", json=SEARCH)
    assert answer.status_code == 200 and answer.json() == [HIT]


def test_a_search_over_some_documents_answers_the_same(data_client: DataClient) -> None:
    answer = data_client([INDEX], [HIT]).post("/images/search", json={**SEARCH, "sha256s": ["a" * 64]})
    assert answer.status_code == 200 and answer.json()[0]["id"] == HIT["id"]


def test_without_the_index_it_is_404(data_client: DataClient) -> None:
    assert data_client([]).post("/images/search", json=SEARCH).status_code == 404


@pytest.mark.parametrize(
    ("index", "body"),
    [
        ({**INDEX, "label": "FRAGMENTOS"}, SEARCH),  # not the pictures' index
        (INDEX, {**SEARCH, "vector": [1.0, 0.0]}),  # other dimensions
    ],
)
def test_another_index_or_vector_is_422(data_client: DataClient, index: GraphRow, body: dict[str, object]) -> None:
    assert data_client([index]).post("/images/search", json=body).status_code == 422


@pytest.mark.parametrize(
    "body",
    [{**SEARCH, "k": 0}, {**SEARCH, "k": 101}, {**SEARCH, "vector": []}, {**SEARCH, "sha256s": []}],
)
def test_out_of_range_is_422(data_client: DataClient, body: dict[str, object]) -> None:
    assert data_client([INDEX]).post("/images/search", json=body).status_code == 422


def test_the_pictures_of_some_documents_come_without_score(data_client: DataClient) -> None:
    row = {**HIT, "score": None}
    answer = data_client([row]).post("/images/by-documents", json={"sha256s": ["a" * 64], "k": 10})
    assert answer.status_code == 200 and answer.json() == [row]
    assert data_client().post("/images/by-documents", json={"sha256s": []}).status_code == 422


def test_the_courses_of_the_parsed_piaa(data_client: DataClient) -> None:
    row = {"name": "BIOQUÍMICA", "activity_code": "0200711", "piaa": "P1", "sha256": "a" * 64}
    answer = data_client([row]).get("/documents/courses")
    assert answer.status_code == 200 and answer.json() == [row]


class _Recording(GraphAdapter):
    """Records each query and answers nothing."""

    def __init__(self) -> None:
        self.queries: list[tuple[str, Parameters | None]] = []

    def verify(self) -> None:
        pass

    def read(self, cypher: LiteralString, parameters: Parameters | None = None) -> list[GraphRow]:
        self.queries.append((cypher, parameters))
        return []

    def write(self, cypher: LiteralString, parameters: Parameters | None = None) -> list[GraphRow]:
        return self.read(cypher, parameters)

    @contextmanager
    def transaction(self) -> Iterator[GraphTransaction]:
        raise AssertionError("no transaction")

    def close(self) -> None:
        pass


def test_the_index_search_reads_the_index_and_the_exact_one_the_property() -> None:
    graph = _Recording()
    pictures = ImageRepository(graph)
    pictures.search("vec_imagen_m_3", [1.0], 5)
    pictures.search_documents("embedding_m_3", [1.0], 5, ["a" * 64])
    (indexed, by_index), (exact, by_documents) = graph.queries
    assert "db.index.vector.queryNodes" in indexed and by_index == {"index": "vec_imagen_m_3", "k": 5, "vector": [1.0]}
    assert "vector.similarity.cosine" in exact and by_documents is not None
    assert (by_documents["property"], by_documents["sha256s"]) == ("embedding_m_3", ["a" * 64])
