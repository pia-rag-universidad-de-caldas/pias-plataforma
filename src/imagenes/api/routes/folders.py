"""GET /folders and POST /folders: the folders of the pictures, one per course (its folded name). Making them is the
only thing imagenes writes on disk: the pictures are put by hand (or by whoever manages the folder)."""

from fastapi import APIRouter, status

from imagenes.api.dependencies import Courses, Disk
from imagenes.api.responses import DOWN, INVALID
from imagenes.api.schemas import NewFolders
from imagenes.config import README, README_TEXT
from imagenes.domain import chosen, courses, folders
from imagenes.models import CreatedFolders, Folder, FoldersRequest

router = APIRouter(prefix="/folders", tags=["folders"])


@router.get("", responses=DOWN)
def list_folders(disk: Disk, source: Courses) -> list[Folder]:
    """Each folder of the disk with how many pictures it has, the course it fills (its folded name) and whether data
    knows that course (`known` false: its pictures won't lead to any PIAA)."""
    return folders(disk.counts(), courses(source.courses()))


@router.post("", status_code=status.HTTP_201_CREATED, responses=DOWN | INVALID)
def create_folders(disk: Disk, source: Courses, body: NewFolders) -> CreatedFolders:
    """Makes the folder of the pictures (with its LEEME.txt, if it has none) and one folder per course: those of
    `courses` (names as data has them or folded ids; one data doesn't know goes to `unknown`) or of every course of
    the parsed PIAA, at most `limit` (those with the most documents first). A folder that exists is left as it is."""
    known = courses(source.courses())
    wanted, unknown = chosen(known, FoldersRequest(tuple(body.courses), body.limit))
    created, existing = disk.create([course.id for course in wanted], README, README_TEXT)
    return CreatedFolders(disk.root(), created, existing, unknown, README)
