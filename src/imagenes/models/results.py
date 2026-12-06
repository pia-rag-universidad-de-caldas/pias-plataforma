"""What a run reports (GET /runs/{id}) and what creating the folders did (POST /folders)."""

from dataclasses import dataclass, field
from enum import StrEnum

from .concepts import Course, PlannedImage


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    FINISHED = "finished"  # it went over every picture (some may have failed: see `failures`)
    FAILED = "failed"  # data or the model went down, or a bug: `error` says why
    INTERRUPTED = "interrupted"  # stored queued or running, but this server isn't running it (it was restarted)
    CANCELLED = "cancelled"  # taken out of the line before its turn, or stopped after a picture


ALIVE = frozenset({RunStatus.QUEUED, RunStatus.RUNNING})


@dataclass(frozen=True)
class RunProgress:
    total: int = 0  # pictures in the folders (each content once)
    embedded: int = 0  # new or changed: their vector was calculated and written
    unchanged: int = 0  # data has them from the same content, model, courses and description
    removed: int = 0  # data had them and no folder has them any more: deleted
    errors: int = 0  # too big, of a type that isn't read, or the model couldn't read it

    @property
    def done(self) -> int:
        return self.embedded + self.unchanged + self.errors


@dataclass(frozen=True)
class ImageFailure:
    path: str  # <folder>/<file>
    error: str


@dataclass(frozen=True)
class Plan:
    """What a run does (domain/plan.py), decided before anything is written."""

    embed: tuple[PlannedImage, ...] = ()
    unchanged: tuple[str, ...] = ()  # ids
    remove: tuple[str, ...] = ()  # ids data has that no folder has any more
    courses: tuple[Course, ...] = ()  # the courses with pictures: their ASIGNATURA (and PERTENECE) are written
    unknown: tuple[str, ...] = ()  # folders whose name is no course data knows: written without a PIAA
    rejected: tuple[ImageFailure, ...] = ()  # pictures that can't be embedded (too big)

    @property
    def total(self) -> int:
        return len(self.embed) + len(self.unchanged) + len(self.rejected)


@dataclass(frozen=True)
class ImageRun:
    """A run: the folders synchronized with data."""

    id: str
    status: RunStatus
    requested: str  # ISO
    model: str
    simulate: bool = False
    force: bool = False  # embed again even what didn't change
    started: str | None = None
    finished: str | None = None
    progress: RunProgress = field(default_factory=RunProgress)
    failures: list[ImageFailure] = field(default_factory=list)
    courses: list[str] = field(default_factory=list)  # the courses with pictures (their ids)
    unknown_folders: list[str] = field(default_factory=list)  # folders that are no course data knows
    error: str | None = None  # why the whole run stopped
    cancel_requested: bool = False  # POST /runs/{id}/cancel: it stops after its current picture


@dataclass(frozen=True)
class CreatedFolders:
    """POST /folders: the folders made for the courses asked (the others are left as they are)."""

    root: str  # the folder of the pictures, absolute
    created: list[str]
    existing: list[str]  # they were already there: untouched
    unknown: list[str]  # courses asked that data doesn't know: no folder
    readme: str  # the LEEME.txt (written only if missing)
