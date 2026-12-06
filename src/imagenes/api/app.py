"""FastAPI application factory for imagenes (mounted by server at /imagenes): the only module that loads the
multimodal model."""

from fastapi import FastAPI

from common.api import error_handlers, process_router
from imagenes.adapters import LocalFolders, SiglipEncoder
from imagenes.models import Encoder, Folders, ImageError, ImageRun, InvalidInput, UpstreamDown

from .app_info import VERSION
from .dependencies import ApiSettings
from .history import stored_runs
from .processes import ImageProcesses
from .registry import RunRegistry
from .routes import ROUTERS
from .work_queue import WorkQueue


def create_app(settings: ApiSettings, encoder: Encoder | None = None, folders: Folders | None = None) -> FastAPI:
    """`encoder` defaults to SiglipEncoder, one for the app: the model stays loaded between requests; `folders`, to
    the folder of settings.folder on disk."""
    app = FastAPI(
        title="prueba-chunking · imagenes",
        version=VERSION,
        description=(
            "The pictures of the courses (feature 064): one folder per course (data/imagenes/<COURSE>/), synchronized "
            "with data by a run (POST /runs): each picture with its vector of SigLIP 2, a model that puts texts and "
            "images in the same space. POST /vectors turns texts or pictures into vectors for whoever searches "
            "(consultas). It only talks to data."
        ),
    )
    app.state.settings = settings
    app.state.encoder = encoder or SiglipEncoder()
    app.state.folders = folders or LocalFolders(settings.folder)
    app.state.registry = RunRegistry()  # the runs of this session
    app.state.queue = WorkQueue()  # one at a time, the others in line

    def stored() -> list[ImageRun]:
        with settings.session() as session:
            return stored_runs(session.runs)

    app.state.processes = ImageProcesses(app.state.queue, app.state.registry, stored)
    # data (or Neo4j behind it) or the model didn't answer: 503; data refused what was sent: 502.
    error_handlers(app, {UpstreamDown: 503, ImageError: 502, InvalidInput: 422})
    for router in ROUTERS:
        app.include_router(router)
    app.include_router(process_router(lambda connection: [connection.app.state.processes]))
    return app
