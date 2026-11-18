"""DocumentSelection (feature 062): which documents a selection takes, for whoever chooses what to process (the
pipeline). data doesn't decide what is processed: it answers which documents of a universe follow the selection.

- universe `parsed`: the JSON nodes parsed (estado `parseado` or `parcial`); `chunked`: those with official chunks
  (estado_chunking `fragmentado`).
- the filters are over the document's RAW (`tipo`, `anio`, `mes`, `semana`, `codigo`): one without a RAW doesn't pass
  a filter.
- `exclude`: without those a chunking experiment already has (its EXP_DOCUMENTO).

Cypher answers the universe filtered and ordered by sha256 (only the ids); the mode (`all`, `sha256s`, `pages`,
`sample`) is applied here, in pick(). Every value goes as a parameter: nothing of whoever asks is concatenated.
"""

import hashlib
import random
from typing import Literal, LiteralString

from data.models import GraphAdapter, Parameters
from data.schema.selection_rules import Selection

type Universe = Literal["parsed", "chunked"]

_UNIVERSES: dict[str, LiteralString] = {
    "parsed": "MATCH (j:JSON) WHERE j.estado IN ['parseado', 'parcial']",
    "chunked": "MATCH (j:JSON) WHERE j.estado_chunking = 'fragmentado'",
}
_FILTERED: LiteralString = """
OPTIONAL MATCH (j)-[:VIENE_DE]->(r:RAW)
WITH j, r
WHERE (NOT $filtered OR (r IS NOT NULL
       AND (size($types) = 0 OR toLower(r.tipo) IN $types)
       AND ($year IS NULL OR r.anio = $year)
       AND ($month IS NULL OR r.mes =~ $month_pattern)
       AND ($week IS NULL OR r.semana = $week)
       AND ($code IS NULL OR r.codigo = $code)))
  AND (size($sha256s) = 0 OR j.id IN $sha256s)
  AND ($exclude IS NULL OR NOT EXISTS {
       MATCH (:EXPERIMENTO {id: $exclude})-[:EXP_TIENE_DOCUMENTO]->(:EXP_DOCUMENTO)-[:EXP_DE]->(j) })
RETURN DISTINCT j.id AS id ORDER BY id
"""
_EXPERIMENT: LiteralString = "MATCH (e:EXPERIMENTO {id: $id}) RETURN e.id AS id"


def _seeded(seed: int, sha256: str) -> str:
    return hashlib.sha256(f"{seed}:{sha256}".encode()).hexdigest()


def pick(ids: list[str], selection: Selection) -> list[str]:
    """The mode over the universe already filtered and ordered by sha256 (with `sha256s`, already only the asked
    ones). `pages`: those pages of `per_page`; `sample`: that many, by the hash of seed + sha256 (the same seed, the
    same sample) or at random without a seed, answered ordered by sha256."""
    if selection.pages is not None and selection.per_page is not None:
        start, end = selection.pages
        return ids[(start - 1) * selection.per_page : end * selection.per_page]
    if selection.sample is not None:
        if selection.seed is None:
            chosen = random.SystemRandom().sample(ids, min(selection.sample, len(ids)))
        else:
            seed = selection.seed
            chosen = sorted(ids, key=lambda sha256: _seeded(seed, sha256))[: selection.sample]
        return sorted(chosen)
    return ids


def month_pattern(month: int | None) -> str | None:
    """`mes` is stored as the corpus folder names it (11_Noviembre): its leading number, with or without a zero."""
    return None if month is None else f"0*{month}(\\D.*)?"


class DocumentSelection:
    def __init__(self, graph: GraphAdapter) -> None:
        self._graph = graph

    def experiment_exists(self, id: str) -> bool:
        return bool(self._graph.read(_EXPERIMENT, {"id": id}))

    def select(self, universe: Universe, selection: Selection, exclude: str | None) -> list[str]:
        """Every document of the selection, ordered by sha256."""
        parameters: Parameters = {
            "filtered": selection.filtered,
            "types": [t.lower() for t in selection.types],
            "year": selection.year,
            "month": selection.month,
            "month_pattern": month_pattern(selection.month),
            "week": selection.week,
            "code": selection.code,
            "sha256s": list(selection.sha256s),
            "exclude": exclude,
        }
        rows = self._graph.read(_UNIVERSES[universe] + _FILTERED, parameters)
        return pick([str(row["id"]) for row in rows], selection)
