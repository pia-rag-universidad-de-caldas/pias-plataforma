"""The labels and relationships imagenes writes are data's (GET /data/schema), between those labels (feature 064)."""

from data.models import Label, RelationshipType
from data.schema import RELATIONSHIPS
from data.schema.vector_rules import VECTOR_LABELS
from imagenes.models import GraphLabel, GraphRelation


def test_every_label_is_in_data() -> None:
    assert {label.value for label in GraphLabel} <= {label.value for label in Label}


def test_every_relationship_is_in_data_between_those_labels() -> None:
    assert {r.value for r in GraphRelation} <= {r.value for r in RelationshipType}
    defined = {(d.type.value, d.source.value, d.target.value) for d in RELATIONSHIPS}
    assert {("ILUSTRA", "IMAGEN", "ASIGNATURA"), ("PERTENECE", "ASIGNATURA", "PIAA")} <= defined


def test_the_pictures_may_have_vectors() -> None:
    assert Label.IMAGEN in VECTOR_LABELS
