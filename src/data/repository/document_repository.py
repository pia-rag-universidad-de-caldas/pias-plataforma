"""DocumentRepository (feature 057): which official documents a text names, by the course they are about.

embeddings leaves on each chunked JSON the course its PIAA is about (`actividad`, its name, and `codigo_actividad`);
a full-text index over both lets consultas find the documents a question names ("¿qué evalúa Psicología de la
percepción?") and search only their chunks. data doesn't decide whether a document is named: it answers the best
matches with Lucene's score and their names, and consultas decides.

`outlines` (feature 065) gives the titles of each chunked document in order, so that consultas compares the structure
of an uploaded document with the corpus.

The text goes as a parameter, its Lucene operators escaped: whoever asks can't write a query, only words.
"""

import re
from typing import LiteralString

from data.models import GraphAdapter, GraphRow

INDEX = "ft_json_actividad"
# The spanish analyzer: lowercase, without stop words ("de", "la") and with light stemming (percepción ~ percepcion).
_CREATE: LiteralString = (
    "CREATE FULLTEXT INDEX ft_json_actividad IF NOT EXISTS FOR (n:JSON) ON EACH [n.actividad, n.codigo_actividad]"
    " OPTIONS { indexConfig: { `fulltext.analyzer`: 'spanish' } }"
)
_SEARCH: LiteralString = """
CALL db.index.fulltext.queryNodes($index, $query, {limit: $k}) YIELD node AS j, score
WHERE j.estado_chunking = 'fragmentado'
OPTIONAL MATCH (j)-[:VIENE_DE]->(r:RAW)
RETURN j.id AS sha256, score, j.actividad AS name, j.codigo_actividad AS activity_code,
       r.origen AS origin, r.codigo AS code
ORDER BY score DESC
"""
# The outline of each chunked document (feature 065): the last title of each SECCION, in order (a section without
# titles, the text before the first one, is left out). Ordered by sha256, a page at a time.
_OUTLINES: LiteralString = """
MATCH (j:JSON) WHERE j.estado_chunking = 'fragmentado'
WITH j ORDER BY j.id SKIP $skip LIMIT $limit
OPTIONAL MATCH (j)-[:VIENE_DE]->(r:RAW)
RETURN j.id AS sha256, j.actividad AS name, j.codigo_actividad AS activity_code, r.origen AS origin, r.codigo AS code,
       COLLECT {
         MATCH (j)-[:TIENE_SECCION]->(s:SECCION) WHERE size(coalesce(s.encabezados, [])) > 0
         RETURN s.encabezados[-1] ORDER BY s.orden
       } AS headings
ORDER BY sha256
"""
_TEXT: LiteralString = """
MATCH (j:JSON {id: $sha256}) WHERE j.estado_chunking = 'fragmentado'
OPTIONAL MATCH (j)-[:VIENE_DE]->(r:RAW)
RETURN j.id AS sha256, j.actividad AS name, j.codigo_actividad AS activity_code, r.origen AS origin, r.codigo AS code,
       r.tipo AS type,
       COLLECT {
         MATCH (j)-[:TIENE_SECCION]->(s:SECCION)
         RETURN {
           headings: coalesce(s.encabezados, []),
           chunks: COLLECT {
             MATCH (s)-[:TIENE_FRAGMENTO]->(f:FRAGMENTOS)
             RETURN {id: f.id, text: f.texto, pages: coalesce(f.paginas, [])} ORDER BY f.indice
           }
         } ORDER BY s.orden
       } AS sections
"""
# The lines of text under each title of a chunked document (feature 066): a line of a chunk is one line, or more if it
# is longer than $width characters (as it would wrap on a page); empty lines don't count. Only sections with a title.
_SPARSE: LiteralString = """
MATCH (j:JSON) WHERE j.estado_chunking = 'fragmentado'
CALL (j) {
  MATCH (j)-[:TIENE_SECCION]->(s:SECCION) WHERE size(coalesce(s.encabezados, [])) > 0
  OPTIONAL MATCH (s)-[:TIENE_FRAGMENTO]->(f:FRAGMENTOS)
  WITH s, sum(CASE WHEN f IS NULL THEN 0 ELSE reduce(n = 0, l IN split(coalesce(f.texto, ''), '\n') |
         n + CASE WHEN size(trim(l)) = 0 THEN 0 ELSE toInteger(ceil(size(l) / toFloat($width))) END) END) AS lines
  RETURN count(s) AS sections, max(lines) AS most, sum(lines) AS total
}
WITH j, sections, most, total WHERE sections >= $min_sections AND most <= $max_lines
OPTIONAL MATCH (j)-[:VIENE_DE]->(r:RAW)
RETURN j.id AS sha256, j.actividad AS name, j.codigo_actividad AS activity_code, r.origen AS origin, r.codigo AS code,
       sections, most AS max_lines, total AS lines
ORDER BY lines, sha256
"""
_COUNT_OUTLINES: LiteralString = "MATCH (j:JSON) WHERE j.estado_chunking = 'fragmentado' RETURN count(j) AS total"
_LUCENE = re.compile(r'([+\-&|!(){}\[\]^"~*?:\\/])')
_WORD = re.compile(r"\w+")
MAX_WORDS = 64  # of the text: a question is short


def lucene_words(text: str) -> str:
    """The words of the text, each one escaped, joined by OR (Lucene's default): never an operator of whoever asks."""
    words = _WORD.findall(text)[:MAX_WORDS]
    return " ".join(_LUCENE.sub(r"\\\1", word) for word in words)


class DocumentRepository:
    def __init__(self, graph: GraphAdapter) -> None:
        self._graph = graph

    def ensure_index(self) -> None:
        """Idempotent; data creates it when it connects."""
        self._graph.write(_CREATE)

    def search(self, text: str, k: int) -> list[GraphRow]:
        """The chunked JSON whose course best matches the words of `text`, best first; [] if it has no words."""
        query = lucene_words(text)
        if not query:
            return []
        return self._graph.read(_SEARCH, {"index": INDEX, "query": query, "k": k})

    def count_outlines(self) -> int:
        """How many chunked documents there are (feature 065)."""
        rows = self._graph.read(_COUNT_OUTLINES)
        total = rows[0]["total"] if rows else 0
        return total if isinstance(total, int) else 0

    def text(self, sha256: str) -> GraphRow | None:
        """{sha256, name, activity_code, origin, code, type, sections: [{headings, chunks: [{id, text, pages}]}]} of
        one chunked document, its sections and chunks in order (feature 065: to read it in the chat); None if it
        isn't chunked."""
        rows = self._graph.read(_TEXT, {"sha256": sha256})
        return rows[0] if rows else None

    def sparse(self, max_lines: int, width: int, min_sections: int) -> list[GraphRow]:
        """{sha256, name, activity_code, origin, code, sections, max_lines, lines} of every chunked document with at
        least `min_sections` titled sections and at most `max_lines` lines of text under each title (feature 066),
        the emptiest first."""
        parameters = {"max_lines": max_lines, "width": width, "min_sections": min_sections}
        return self._graph.read(_SPARSE, parameters)

    def outlines(self, skip: int, limit: int) -> list[GraphRow]:
        """{sha256, name, activity_code, origin, code, headings} of a page of the chunked documents (feature 065)."""
        return self._graph.read(_OUTLINES, {"skip": skip, "limit": limit})
