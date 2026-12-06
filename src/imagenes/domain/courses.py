"""The courses: data's documents grouped by their folded name (names.py), the folders to make for them and what each
folder of the disk is.

data answers one row per PIAA document with the course its header names. "BIOQUÍMICA" of one program and "BIOQUIMICA"
of two others are one course, with the three codes and their PIAA: a picture is put once and illustrates them all."""

from collections import Counter
from collections.abc import Mapping, Sequence

from imagenes.models import Course, CourseRow, Folder, FoldersRequest

from .names import fold


def _accented(name: str) -> bool:
    return any(not c.isascii() for c in name)


def courses(rows: Sequence[CourseRow]) -> list[Course]:
    """One per folded name, ordered by id. Its name is the one most of its documents write (on a tie, the one with
    accents: "BIOQUÍMICA" over "BIOQUIMICA")."""
    groups: dict[str, list[CourseRow]] = {}
    for row in rows:
        id = fold(row.name)
        if id:
            groups.setdefault(id, []).append(row)
    found: list[Course] = []
    for id, members in sorted(groups.items()):
        names = Counter(" ".join(row.name.split()) for row in members)
        name = max(names, key=lambda n: (names[n], _accented(n), n))
        codes = tuple(sorted({row.activity_code for row in members if row.activity_code}))
        piaa = tuple(sorted({row.piaa for row in members}))
        found.append(Course(id, name, codes, piaa, len({row.sha256 for row in members}), folder=id))
    return found


def chosen(known: Sequence[Course], request: FoldersRequest) -> tuple[list[Course], list[str]]:
    """The courses whose folders are made, and those asked for that data doesn't know. Without `courses`, every one,
    those with the most documents first; `limit` keeps the first ones."""
    by_id = {course.id: course for course in known}
    if request.courses:
        wanted = list(dict.fromkeys(fold(name) for name in request.courses))
        found = [by_id[id] for id in wanted if id in by_id]
        unknown = [name for name in request.courses if fold(name) not in by_id]
    else:
        found, unknown = sorted(known, key=lambda c: (-c.documents, c.id)), []
    return (found if request.limit is None else found[: request.limit]), unknown


def folders(counts: Mapping[str, int], known: Sequence[Course]) -> list[Folder]:
    """What each folder of the disk is: the course it fills and whether data knows that course."""
    ids = {course.id for course in known}
    return [Folder(name, fold(name), count, fold(name) in ids) for name, count in sorted(counts.items())]
