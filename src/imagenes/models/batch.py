"""What imagenes writes in the graph, as batches (POST /data/batch). Labels and relationship types are data's (it owns
the schema; a test checks each one is there); their VALUES and the property names stay in Spanish."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

type Properties = Mapping[str, object]  # in practice built from the TypedDicts of stored.py


class GraphLabel(StrEnum):
    IMAGEN = "IMAGEN"  # a picture, with its content (base64) and its vector
    ASIGNATURA = "ASIGNATURA"  # a course: its id is the folded name, the folder of its pictures
    PIAA = "PIAA"  # only linked: parsing creates them
    CORRIDA_IMAGENES = "CORRIDA_IMAGENES"  # the record of a run


class GraphRelation(StrEnum):
    ILUSTRA = "ILUSTRA"  # IMAGEN → ASIGNATURA (not composition)
    PERTENECE = "PERTENECE"  # ASIGNATURA → PIAA (of the original design)


class NodeWrite(StrEnum):
    """data's NodeMode."""

    REPLACE = "replace"
    ENSURE = "ensure"
    MERGE = "merge"


@dataclass(frozen=True)
class NodeKey:
    label: GraphLabel
    id: str


@dataclass(frozen=True)
class GraphNode:
    key: NodeKey
    properties: Properties = field(default_factory=dict)
    mode: NodeWrite = NodeWrite.MERGE


@dataclass(frozen=True)
class GraphLink:
    type: GraphRelation
    source: NodeKey
    target: NodeKey


@dataclass(frozen=True)
class GraphBatch:
    """Written all or nothing. imagenes never uses replace_from: an image whose courses changed is deleted first."""

    nodes: list[GraphNode]
    links: list[GraphLink] = field(default_factory=list)
