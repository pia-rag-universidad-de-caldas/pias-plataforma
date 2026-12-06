"""Route dependencies: the settings, the registry, the line, the model, the folders and the ports over data."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, Request

from imagenes.adapters import HttpSession, project_folder
from imagenes.config import DATA_PATH
from imagenes.models import CourseSource, Encoder, Folders, ImageStore, RunStore

from .registry import RunRegistry
from .work_queue import WorkQueue


@dataclass(frozen=True)
class ApiSettings:
    self_url: str  # base URL of the server that mounts the modules (ServerSettings.self_url)
    data_path: str = DATA_PATH  # prefix of data in that server: the only module imagenes talks to
    folder: str = field(default_factory=project_folder)  # the folder of the pictures (serve --images)

    def session(self) -> HttpSession:
        return HttpSession(self.self_url, self.data_path)


def _settings(request: Request) -> ApiSettings:
    settings: ApiSettings = request.app.state.settings
    return settings


def _encoder(request: Request) -> Encoder:
    """One for the whole app: the model stays loaded between requests."""
    encoder: Encoder = request.app.state.encoder
    return encoder


def _folders(request: Request) -> Folders:
    folders: Folders = request.app.state.folders
    return folders


def _registry(request: Request) -> RunRegistry:
    registry: RunRegistry = request.app.state.registry
    return registry


def _queue(request: Request) -> WorkQueue:
    queue: WorkQueue = request.app.state.queue
    return queue


def _session(settings: Annotated[ApiSettings, Depends(_settings)]) -> Iterator[HttpSession]:
    """One HTTP session to data per request."""
    with settings.session() as session:
        yield session


def _courses(session: Annotated[HttpSession, Depends(_session)]) -> CourseSource:
    return session.courses


def _images(session: Annotated[HttpSession, Depends(_session)]) -> ImageStore:
    return session.images


def _runs(session: Annotated[HttpSession, Depends(_session)]) -> RunStore:
    return session.runs


# Types for route parameters: `def route(encoder: Encoding) -> ...`.
Settings = Annotated[ApiSettings, Depends(_settings)]
Encoding = Annotated[Encoder, Depends(_encoder)]
Disk = Annotated[Folders, Depends(_folders)]
Registry = Annotated[RunRegistry, Depends(_registry)]
Queue = Annotated[WorkQueue, Depends(_queue)]
Courses = Annotated[CourseSource, Depends(_courses)]
Images = Annotated[ImageStore, Depends(_images)]
StoredRuns = Annotated[RunStore, Depends(_runs)]
