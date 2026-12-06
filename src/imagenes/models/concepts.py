"""What lives in memory: the courses data knows, the pictures in the folders and what a run plans to do with them."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CourseRow:
    """One PIAA document and the course it is about, as data answers it (GET /data/documents/courses)."""

    name: str  # actividad, as embeddings read it from the header: BIOQUÍMICA and BIOQUIMICA are two names
    activity_code: str | None
    piaa: str  # the PIAA's id
    sha256: str  # its JSON


@dataclass(frozen=True)
class Course:
    """A course: every document whose name folds to the same id (domain/names.py), whatever its program."""

    id: str  # the folded name: the folder of its pictures and the id of its ASIGNATURA (BIOQUIMICA)
    name: str  # as most of its documents write it (BIOQUÍMICA)
    codes: tuple[str, ...] = ()  # its activity codes (0200711, 0240213...), one per program
    piaa: tuple[str, ...] = ()  # the PIAA of its documents
    documents: int = 0
    folder: str = ""  # its folder as it is on disk (made by hand it may be "Bioquímica"); its id by default


@dataclass(frozen=True)
class ImageFile:
    """A picture in a course folder, as the disk has it (adapters/local_folders.py)."""

    folder: str  # the folder's name, as it is on disk
    name: str  # the file's name
    path: str  # <folder>/<name>: relative to the folder of the pictures
    size: int  # bytes
    sha256: str  # of its content: the IMAGEN's id (the same picture in two folders is one)
    description: str | None = None  # the text of its .txt (same name), if it has one


@dataclass(frozen=True)
class StoredImage:
    """An IMAGEN as data has it, without its content nor its vector."""

    id: str
    fingerprint: str | None  # huella_imagen: what its vector was calculated from


@dataclass(frozen=True)
class VectorIndexSpec:
    """The vector index of the pictures, as imagenes asks data for it: data creates and checks it, never names it."""

    name: str
    label: str  # IMAGEN
    property: str  # embedding_<model>_<dim>
    dimensions: int


@dataclass(frozen=True)
class Folder:
    """A course folder (GET /folders): how many pictures it has and whether it is a course data knows."""

    name: str
    course: str  # its folded name: the ASIGNATURA it fills
    images: int
    known: bool  # some PIAA document is about that course


@dataclass(frozen=True)
class PlannedImage:
    """A picture a run embeds: one per content, with every folder it is in."""

    id: str  # the sha256 of its content
    name: str  # the file's name (of its first path)
    path: str  # its first path (<folder>/<name>), the one that is read
    mime: str
    size: int
    description: str
    courses: tuple[str, ...]  # the ids of the courses it illustrates (its folders, folded), ordered
    fingerprint: str
    paths: tuple[str, ...] = field(default_factory=tuple)  # every path with that content
    replaces: bool = False  # data has it with another fingerprint: it is deleted before it is written again
