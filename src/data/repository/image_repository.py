"""ImageRepository (feature 064): the pictures of the courses, searched by their multimodal vector or by the documents
of their courses.

    (:IMAGEN)-[:ILUSTRA]->(:ASIGNATURA)-[:PERTENECE]->(:PIAA)-[:ES]->(:JSON)

Each hit comes with its courses (ASIGNATURA id and name) and the documents (JSON sha256) of their PIAA, so that whoever
searches can go on from an image to the text of its courses. The index name and the vector go as parameters; the
vector property (validated by cypher.py) is concatenated only where Neo4j needs it, as in VectorRepository.
"""

from typing import LiteralString

from data.models import GraphAdapter, GraphRow, Parameters

# What every query returns for an image: its facts, its courses and the documents of their PIAA.
_HIT: LiteralString = """
OPTIONAL MATCH (i)-[:ILUSTRA]->(a:ASIGNATURA)
OPTIONAL MATCH (a)-[:PERTENECE]->(:PIAA)-[:ES]->(j:JSON)
WITH i, score, collect(DISTINCT a) AS courses, collect(DISTINCT j.id) AS sha256s
RETURN i.id AS id, score, i.nombre AS name, i.archivo AS file, i.mime AS mime, i.descripcion AS description,
       [c IN courses | c.id] AS courses, [c IN courses | c.nombre] AS course_names, sha256s
ORDER BY score DESC, id
"""
# Every image, by the index (approximate, the fastest).
_SEARCH: LiteralString = (
    """
CALL db.index.vector.queryNodes($index, $k, $vector) YIELD node AS i, score
"""
    + _HIT
)
# Only the images of the courses of some documents (a question that names a course): an exact search over their
# vectors, with the same score the index gives (vector.similarity.cosine, 0 to 1). A course has a handful of images.
_DOCUMENTS_SEARCH: LiteralString = (
    """
MATCH (j:JSON)<-[:ES]-(:PIAA)<-[:PERTENECE]-(:ASIGNATURA)<-[:ILUSTRA]-(i:IMAGEN)
WHERE j.id IN $sha256s AND i[$property] IS NOT NULL
WITH DISTINCT i
WITH i, vector.similarity.cosine(i[$property], $vector) AS score
ORDER BY score DESC
LIMIT $k
"""
    + _HIT
)
# The images of the courses of some documents, without a vector (the bridge: text → documents → their images). Each
# one says which of those documents its courses have, so that whoever asks ranks it by them.
_OF_DOCUMENTS: LiteralString = """
MATCH (j:JSON)<-[:ES]-(:PIAA)<-[:PERTENECE]-(a:ASIGNATURA)<-[:ILUSTRA]-(i:IMAGEN)
WHERE j.id IN $sha256s
WITH i, collect(DISTINCT a) AS courses, collect(DISTINCT j.id) AS sha256s
RETURN i.id AS id, null AS score, i.nombre AS name, i.archivo AS file, i.mime AS mime,
       i.descripcion AS description, [c IN courses | c.id] AS courses, [c IN courses | c.nombre] AS course_names,
       sha256s
ORDER BY id
LIMIT $k
"""


class ImageRepository:
    def __init__(self, graph: GraphAdapter) -> None:
        self._graph = graph

    def search(self, index: str, vector: list[float], k: int) -> list[GraphRow]:
        """The `k` images closest to the vector, best first."""
        return self._graph.read(_SEARCH, {"index": index, "vector": vector, "k": k})

    def search_documents(self, property: str, vector: list[float], k: int, sha256s: list[str]) -> list[GraphRow]:
        """Only the images of the courses of those documents, by the vectors of `property` (the index's)."""
        parameters: Parameters = {"property": property, "vector": vector, "k": k, "sha256s": list(sha256s)}
        return self._graph.read(_DOCUMENTS_SEARCH, parameters)

    def of_documents(self, sha256s: list[str], k: int) -> list[GraphRow]:
        """The images of the courses of those documents (no score), each with the documents of the list it reaches."""
        return self._graph.read(_OF_DOCUMENTS, {"sha256s": list(sha256s), "k": k})
