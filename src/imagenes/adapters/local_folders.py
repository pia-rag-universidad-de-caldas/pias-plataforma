"""LocalFolders: the folder of the pictures on disk, the only place of imagenes that touches it (pathlib).

    data/imagenes/
    ├── LEEME.txt
    ├── BIOQUIMICA/
    │   ├── ciclo_de_krebs.png
    │   └── ciclo_de_krebs.txt      (its description, optional)
    └── TOPOGRAFIA/...

Only the files of a known type at the first level of each folder are pictures; a folder or file whose name starts
with a dot is left out. Every path given out is relative to the root, and one that would go out of it can't be read.
"""

import hashlib
from collections.abc import Sequence
from pathlib import Path

from imagenes.config import DESCRIPTION_EXTENSION, IMAGE_TYPES, IMAGES_FOLDER, MAX_DESCRIPTION
from imagenes.models import ImageError, ImageFile

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_CHUNK = 1024 * 1024


def project_folder(relative: str = IMAGES_FOLDER) -> str:
    """A folder of the project, absolute (the default folder of the pictures)."""
    return str(_PROJECT_ROOT / relative)


def _hidden(path: Path) -> bool:
    return path.name.startswith(".")


def _sha256(path: Path) -> str:
    """Of the file's content, read by parts; empty if the disk can't read it."""
    digest = hashlib.sha256()
    try:
        with path.open("rb") as file:
            while block := file.read(_CHUNK):
                digest.update(block)
    except OSError:
        return ""
    return digest.hexdigest()


def _description(picture: Path) -> str | None:
    text = picture.with_suffix(DESCRIPTION_EXTENSION)
    if not text.is_file():
        return None
    try:
        return text.read_text(encoding="utf-8", errors="replace")[: MAX_DESCRIPTION * 2]
    except OSError:
        return None


class LocalFolders:
    def __init__(self, root: str | None = None) -> None:
        self._root = Path(root or project_folder())

    def root(self) -> str:
        return str(self._root.resolve())

    def exists(self) -> bool:
        return self._root.is_dir()

    def _folders(self) -> list[Path]:
        if not self.exists():
            return []
        return sorted(p for p in self._root.iterdir() if p.is_dir() and not _hidden(p))

    @staticmethod
    def _pictures(folder: Path) -> list[Path]:
        try:
            found = [p for p in folder.iterdir() if p.is_file() and not _hidden(p)]
        except OSError:
            return []
        return sorted(p for p in found if p.suffix.lower() in IMAGE_TYPES)

    def images(self) -> list[ImageFile]:
        found: list[ImageFile] = []
        for folder in self._folders():
            for picture in self._pictures(folder):
                try:
                    size = picture.stat().st_size
                except OSError:
                    size = 0
                path = f"{folder.name}/{picture.name}"
                found.append(ImageFile(folder.name, picture.name, path, size, _sha256(picture), _description(picture)))
        return found

    def counts(self) -> dict[str, int]:
        return {folder.name: len(self._pictures(folder)) for folder in self._folders()}

    def read(self, path: str) -> bytes:
        file = (self._root / path).resolve()
        if not file.is_relative_to(self._root.resolve()):
            raise ImageError(f"{path} is outside the folder of the pictures")
        try:
            return file.read_bytes()
        except OSError as error:
            raise ImageError(f"the disk can't read {path}: {error.strerror or error}") from error

    def create(self, names: Sequence[str], readme_name: str, readme: str) -> tuple[list[str], list[str]]:
        self._root.mkdir(parents=True, exist_ok=True)
        guide = self._root / readme_name
        if not guide.exists():
            guide.write_text(readme, encoding="utf-8")
        created: list[str] = []
        existing: list[str] = []
        for name in names:
            folder = self._root / name
            if folder.is_dir():
                existing.append(name)
            else:
                folder.mkdir()
                created.append(name)
        return created, existing
