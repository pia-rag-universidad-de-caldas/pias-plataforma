"""The batches of a run (POST /data/batch).

    (:IMAGEN)-[:ILUSTRA]->(:ASIGNATURA)-[:PERTENECE]->(:PIAA)

The courses go first, with merge (their PIAA are linked again: a new program's PIAA joins its course); then each
picture alone, so that one data refuses fails alone. A picture is written whole (`replace`): its content in base64,
its description, its courses and its vector in the model's property."""

import base64
from collections.abc import Sequence

from common.clock import now
from imagenes.config import IMAGE_VERSION
from imagenes.models import (
    Course,
    CourseProperties,
    GraphBatch,
    GraphLabel,
    GraphLink,
    GraphNode,
    GraphRelation,
    ImageProperties,
    NodeKey,
    NodeWrite,
    PlannedImage,
)


def course_batch(courses: Sequence[Course]) -> GraphBatch:
    """Each course's ASIGNATURA (merge) and its PERTENECE to the PIAA of its documents."""
    nodes: list[GraphNode] = []
    links: list[GraphLink] = []
    for course in courses:
        key = NodeKey(GraphLabel.ASIGNATURA, course.id)
        properties: CourseProperties = {
            "nombre": course.name,
            "codigos": list(course.codes),
            "carpeta": course.folder or course.id,
            "documentos": course.documents,
        }
        nodes.append(GraphNode(key, properties))
        links += [GraphLink(GraphRelation.PERTENECE, key, NodeKey(GraphLabel.PIAA, piaa)) for piaa in course.piaa]
    return GraphBatch(nodes, links)


def image_batch(image: PlannedImage, content: bytes, vector: list[float], model: str, property: str) -> GraphBatch:
    """The IMAGEN (replace), with its vector in `property` (the index's), and its ILUSTRA to each of its courses,
    whose ASIGNATURA course_batch wrote."""
    key = NodeKey(GraphLabel.IMAGEN, image.id)
    stored: ImageProperties = {
        "nombre": image.name,
        "archivo": image.path,
        "archivos": list(image.paths or (image.path,)),
        "mime": image.mime,
        "bytes": len(content),
        "descripcion": image.description,
        "contenido": base64.b64encode(content).decode("ascii"),
        "asignaturas": list(image.courses),
        "modelo_imagen": model,
        "version_imagen": IMAGE_VERSION,
        "huella_imagen": image.fingerprint,
        "embebida_en": now(),
    }
    properties: dict[str, object] = {**stored, property: vector}
    links = [GraphLink(GraphRelation.ILUSTRA, key, NodeKey(GraphLabel.ASIGNATURA, c)) for c in image.courses]
    return GraphBatch([GraphNode(key, properties, NodeWrite.REPLACE)], links)
