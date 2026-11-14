"""POST /documents/search (feature 057): the documents of the courses a text names."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from data.models import GraphRow
from data.repository.document_repository import lucene_words

DataClient = Callable[..., TestClient]
ROW: GraphRow = {
    "sha256": "a",
    "score": 4.5,
    "name": "PSICOLOGÍA DE LA PERCEPCIÓN",
    "activity_code": "0100105",
    "origin": "2020/x.pdf",
    "code": "000944",
}


def test_a_search_answers_the_documents_with_their_course(data_client: DataClient) -> None:
    answer = data_client([ROW]).post("/documents/search", json={"text": "psicología de la percepción"})
    assert answer.status_code == 200 and answer.json() == [{**ROW, "score": 4.5}]


@pytest.mark.parametrize("body", [{"text": "x", "k": 0}, {"text": "x" * 2001}])
def test_out_of_range_is_422(data_client: DataClient, body: dict[str, object]) -> None:
    assert data_client().post("/documents/search", json=body).status_code == 422


def test_only_words_reach_lucene() -> None:
    assert lucene_words('¿qué evalúa "Cálculo" AND title:x*?') == "qué evalúa Cálculo AND title x"
