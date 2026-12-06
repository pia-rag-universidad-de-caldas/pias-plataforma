"""What is asked: a run over the folders (they are always all synchronized) and the folders to create."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RunRequest:
    simulate: bool = False  # only say what it would do: nothing is calculated nor written
    force: bool = False  # embed again even what didn't change


@dataclass(frozen=True)
class FoldersRequest:
    """The folders to create: those of these courses (names or ids, folded when compared), or of every course data
    knows; at most `limit` (the courses with the most documents first)."""

    courses: tuple[str, ...] = ()
    limit: int | None = None
