"""What is stored in the graph: one TypedDict per shape, used by who writes it (domain/) and by who reads it (the
mappers), so that a misspelled key is a mypy error. The keys are Neo4j property names: Spanish.

The vector's property carries the model in its name (`embedding_<model>_<dim>`, as in embeddings since feature 055:
domain/indexes.py builds it), so it can't be a key of a TypedDict: the domain puts it next to the fixed ones."""

from typing import TypedDict


class ImageProperties(TypedDict):
    """An IMAGEN: the picture, what describes it and what its vector was calculated from."""

    nombre: str  # the file's name
    archivo: str  # <folder>/<file>: its first path in the folder of the pictures
    archivos: list[str]  # every path with that content
    mime: str
    bytes: int
    descripcion: str  # its .txt, or its file's name made words
    contenido: str  # the file, in base64 (like a RAW): GET /imagenes/images/{id}/file serves it
    asignaturas: list[str]  # the ids of the courses it illustrates (also its ILUSTRA)
    modelo_imagen: str
    version_imagen: int
    huella_imagen: str  # content + model + version + courses + description: what didn't change is skipped
    embebida_en: str


class CourseProperties(TypedDict):
    """An ASIGNATURA: a course, by its folded name."""

    nombre: str  # as most of its documents write it
    codigos: list[str]  # its activity codes
    carpeta: str  # the folder of its pictures
    documentos: int  # PIAA documents about it (0: a folder data doesn't know)


class RunProperties(TypedDict):
    """A CORRIDA_IMAGENES node: the run as GET answers it (`detalle`, JSON)."""

    estado: str
    inicio: str
    detalle: str
