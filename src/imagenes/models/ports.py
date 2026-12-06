"""What the domain asks of the outside, and the errors of each side. data is reached over HTTP (adapters/data/); the
folders are the disk (adapters/local_folders.py) and the Encoder is the multimodal model (adapters/siglip_encoder.py).
"""

from collections.abc import Sequence
from typing import Protocol

from .batch import GraphBatch
from .concepts import CourseRow, ImageFile, StoredImage, VectorIndexSpec


class UpstreamDown(Exception):
    """data doesn't answer, or the model can't be loaded: it stops the run; nothing more is written. 503."""


class ImageError(Exception):
    """Only this picture fails (the model can't read it, the disk can't give it, data refused it): the others go on."""


class InvalidInput(Exception):
    """What was sent to POST /vectors can't be read (not base64, not an image): 422."""


class CourseSource(Protocol):
    """data: the courses of the PIAA documents."""

    def courses(self) -> list[CourseRow]:
        """One row per PIAA document whose course is known (GET /data/documents/courses)."""
        ...


class ImageStore(Protocol):
    """data: the pictures, their courses and their index."""

    def stored(self) -> list[StoredImage]:
        """Every IMAGEN, without its content nor its vector."""
        ...

    def ensure_index(self, index: VectorIndexSpec) -> None:
        """Creates it if missing; UpstreamDown if one with that name exists with another definition."""
        ...

    def save(self, batch: GraphBatch) -> None:
        """All of it or nothing; ImageError if data refuses it."""
        ...

    def delete(self, id: str) -> bool:
        """The IMAGEN and its relationships; False if there was none."""
        ...

    def content(self, id: str) -> tuple[str, bytes] | None:
        """(mime, bytes) of a stored picture; None if there is none."""
        ...


class RunStore(Protocol):
    """The record of the runs (CORRIDA_IMAGENES): each one as the JSON GET answers (api/history.py)."""

    def save(self, id: str, status: str, requested: str, detail: str) -> None: ...

    def details(self) -> list[str]:
        """Every stored one, as its JSON."""
        ...

    def detail(self, id: str) -> str | None: ...


class Folders(Protocol):
    """The folder of the pictures: one folder per course."""

    def root(self) -> str:
        """Its absolute path."""
        ...

    def exists(self) -> bool: ...

    def images(self) -> list[ImageFile]:
        """The pictures of every course folder (the files of a known type at its first level), ordered by path."""
        ...

    def counts(self) -> dict[str, int]:
        """How many pictures each course folder has, by its name on disk (only what is listed, nothing is read)."""
        ...

    def read(self, path: str) -> bytes:
        """The content of a picture (`path` as images() gives it); ImageError if it can't be read."""
        ...

    def create(self, names: Sequence[str], readme_name: str, readme: str) -> tuple[list[str], list[str]]:
        """Makes the folder (and its readme, if missing) and these course folders: (created, already there)."""
        ...


class Encoder(Protocol):
    """The multimodal model: texts and images in the same space of vectors, normalized."""

    def available(self) -> bool:
        """Whether torch, transformers and pillow are installed (the `images` extra), without loading the model."""
        ...

    def cached(self) -> bool:
        """Whether the model is already downloaded (nothing is loaded nor downloaded to know it)."""
        ...

    def images(self, contents: Sequence[bytes]) -> list[list[float]]:
        """One vector per picture, in order. ImageError if one can't be read as an image (whoever calls tries them
        one at a time to know which); UpstreamDown if the model can't be loaded or fails."""
        ...

    def texts(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per text, in order; what is longer than the model reads is cut. UpstreamDown as images()."""
        ...
