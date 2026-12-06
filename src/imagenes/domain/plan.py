"""What a run does with the folders, decided before anything is written: a run synchronizes.

- One IMAGEN per content (its sha256): the same picture in two folders illustrates both courses and is kept once.
- Its fingerprint is its content, the model, IMAGE_VERSION, its courses and its description: if data has it with the
  same one, it is `unchanged` (skipped); with another one (it moved folder, its .txt changed), it is embedded again,
  deleting it first so that its ILUSTRA are those of now; `force` embeds every one again.
- What data has and no folder has any more is removed.
- A picture over MAX_IMAGE_BYTES, empty or that the disk couldn't read is `rejected`: it fails alone.
- A folder whose name is no course data knows is still a course (its ASIGNATURA, without PIAA): `unknown`."""

import hashlib
from collections.abc import Sequence
from dataclasses import replace

from imagenes.config import IMAGE_VERSION, MAX_IMAGE_BYTES
from imagenes.models import Course, ImageFailure, ImageFile, Plan, PlannedImage, StoredImage

from .names import described, fold, mime


def fingerprint(sha256: str, model: str, courses: Sequence[str], description: str) -> str:
    text = "|".join([str(IMAGE_VERSION), model, sha256, ",".join(courses), description])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _rejected(file: ImageFile) -> str | None:
    """Why the picture can't be embedded; None if it can."""
    if not fold(file.folder):
        return "its folder's name has no letter nor digit: it is no course"
    if mime(file.name) is None:
        return "it isn't a type of picture that is read"
    if not file.sha256:
        return "the disk couldn't read it"
    if file.size == 0:
        return "it is empty"
    if file.size > MAX_IMAGE_BYTES:
        return f"it weighs {file.size / 2**20:.1f} MiB: at most {MAX_IMAGE_BYTES // 2**20} MiB"
    return None


def _description(files: Sequence[ImageFile]) -> str:
    """Of its first path; the others' if they say something else, after it."""
    found = list(dict.fromkeys(described(f.name, f.description) for f in files))
    return described("", "; ".join(found))


def plan(
    files: Sequence[ImageFile], stored: Sequence[StoredImage], known: Sequence[Course], model: str, force: bool = False
) -> Plan:
    rejected: list[ImageFailure] = []
    contents: dict[str, list[ImageFile]] = {}
    for file in sorted(files, key=lambda f: f.path):
        problem = _rejected(file)
        if problem is None:
            contents.setdefault(file.sha256, []).append(file)
        else:
            rejected.append(ImageFailure(file.path, problem))
    current = {image.id: image.fingerprint for image in stored}
    embed: list[PlannedImage] = []
    unchanged: list[str] = []
    folders: dict[str, str] = {}  # course id → its first folder on disk
    for sha256, same in contents.items():
        courses = tuple(sorted({fold(f.folder) for f in same}))
        for f in same:
            folders.setdefault(fold(f.folder), f.folder)
        description = _description(same)
        printed = fingerprint(sha256, model, courses, description)
        if not force and current.get(sha256) == printed:
            unchanged.append(sha256)
            continue
        first = same[0]
        embed.append(
            PlannedImage(
                sha256,
                first.name,
                first.path,
                mime(first.name) or "application/octet-stream",
                first.size,
                description,
                courses,
                printed,
                tuple(f.path for f in same),
                sha256 in current,
            )
        )
    by_id = {course.id: course for course in known}
    used = [
        replace(by_id[id], folder=folder) if id in by_id else Course(id, folder, folder=folder)
        for id, folder in sorted(folders.items())
    ]
    return Plan(
        embed=tuple(embed),
        unchanged=tuple(unchanged),
        remove=tuple(sorted(id for id in current if id not in contents)),
        courses=tuple(used),
        unknown=tuple(folder for id, folder in sorted(folders.items()) if id not in by_id),
        rejected=tuple(rejected),
    )
