"""Fakes of imagenes (feature 064) a test also names as a type: data (fakes.FakeData plus GET /data/documents/courses),
the multimodal model and the folder of the pictures, in memory."""

import hashlib
from collections.abc import Sequence

import httpx
from fakes import FakeData

from imagenes.adapters import HttpSession
from imagenes.config import DIMENSIONS
from imagenes.models import ImageError, ImageFile, UpstreamDown

PICTURE = b"\x89PNG fake picture"  # what FakeEncoder reads as an image: anything that starts with PNG's signature


def course_row(name: str, piaa: str, sha256: str, code: str | None = None) -> dict[str, object]:
    """A row of GET /data/documents/courses."""
    return {"name": name, "activity_code": code, "piaa": piaa, "sha256": sha256}


class FakeImagenesData(FakeData):
    """data with the courses of its documents; the PIAA of those rows are in the graph (PERTENECE reaches them)."""

    def __init__(self, rows: Sequence[dict[str, object]] = ()) -> None:
        super().__init__()
        self.rows: list[dict[str, object]] = []
        self.set_rows(rows)

    def set_rows(self, rows: Sequence[dict[str, object]]) -> None:
        self.rows = list(rows)
        for row in self.rows:
            self.nodes.setdefault(("PIAA", str(row["piaa"])), {})

    def handle(self, request: httpx.Request) -> httpx.Response:
        if not self.down and request.method == "GET" and request.url.path == "/data/documents/courses":
            return httpx.Response(200, json=self.rows)
        return super().handle(request)

    def session(self) -> HttpSession:
        return HttpSession("http://server", transport=httpx.MockTransport(self.handle))


def vector(seed: bytes | str) -> list[float]:
    """A normalized vector of the model's dimensions, the same for the same seed."""
    digest = hashlib.sha256(seed if isinstance(seed, bytes) else seed.encode("utf-8")).digest()
    position = int.from_bytes(digest[:2], "big") % DIMENSIONS
    return [1.0 if i == position else 0.0 for i in range(DIMENSIONS)]


class FakeEncoder:
    """The Encoder port: a picture is anything that starts with PNG's signature; `installed` False is the model
    missing (UpstreamDown); `dimensions` changes what it gives (a broken model)."""

    def __init__(self, installed: bool = True, dimensions: int = DIMENSIONS) -> None:
        self.installed = installed
        self.dimensions = dimensions
        self.batches: list[int] = []  # the size of each call to images()
        self.texts_asked: list[str] = []

    def available(self) -> bool:
        return self.installed

    def cached(self) -> bool:
        return self.installed

    def _check(self) -> None:
        if not self.installed:
            raise UpstreamDown("torch, transformers and pillow aren't installed: uv sync --extra images")

    def images(self, contents: Sequence[bytes]) -> list[list[float]]:
        self._check()
        self.batches.append(len(contents))
        for content in contents:
            if not content.startswith(b"\x89PNG"):
                raise ImageError("cannot identify image file")
        return [vector(content)[: self.dimensions] for content in contents]

    def texts(self, texts: Sequence[str]) -> list[list[float]]:
        self._check()
        self.texts_asked += texts
        return [vector(text.lower()) for text in texts]


class FakeFolders:
    """The Folders port over a dict: path (`FOLDER/name`) → content, and the descriptions (.txt) by path."""

    def __init__(self, files: dict[str, bytes] | None = None, descriptions: dict[str, str] | None = None) -> None:
        self.files = dict(files or {})
        self.descriptions = dict(descriptions or {})
        self.unreadable: set[str] = set()  # paths the disk can't give
        self.made: list[str] = []
        self.readme: tuple[str, str] | None = None

    def root(self) -> str:
        return "/fake/imagenes"

    def exists(self) -> bool:
        return True

    def images(self) -> list[ImageFile]:
        found = []
        for path, content in sorted(self.files.items()):
            folder, name = path.split("/", 1)
            sha256 = "" if path in self.unreadable else hashlib.sha256(content).hexdigest()
            found.append(ImageFile(folder, name, path, len(content), sha256, self.descriptions.get(path)))
        return found

    def counts(self) -> dict[str, int]:
        found: dict[str, int] = dict.fromkeys(self.made, 0)
        for path in self.files:
            folder = path.split("/", 1)[0]
            found[folder] = found.get(folder, 0) + 1
        return found

    def read(self, path: str) -> bytes:
        if path in self.unreadable or path not in self.files:
            raise ImageError(f"the disk can't read {path}")
        return self.files[path]

    def create(self, names: Sequence[str], readme_name: str, readme: str) -> tuple[list[str], list[str]]:
        self.readme = (readme_name, readme)
        existing = [name for name in names if name in self.counts()]
        created = [name for name in names if name not in existing]
        self.made += created
        return created, existing
