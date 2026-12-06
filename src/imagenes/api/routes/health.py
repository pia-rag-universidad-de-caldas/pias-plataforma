"""GET /health: whether torch, transformers and pillow are installed (without loading the model), whether the model is
downloaded, whether data answers and where the folder of the pictures is. imagenes talks to no other module."""

from fastapi import APIRouter

from common.http import responds
from imagenes.api.app_info import VERSION
from imagenes.api.dependencies import Disk, Encoding, Settings
from imagenes.api.schemas import HealthStatus

router = APIRouter(tags=["health"])


@router.get("/health")
def health(settings: Settings, encoder: Encoding, folders: Disk) -> HealthStatus:
    # Synchronous route: it runs in a thread, so the server is free to answer the request it makes to itself.
    installed = encoder.available()
    data = responds(settings.self_url, f"{settings.data_path}/health")
    return HealthStatus(
        status="ok" if installed and data else "degraded",
        version=VERSION,
        model="installed" if installed else "missing",
        cached=installed and encoder.cached(),
        data="ok" if data else "unavailable",
        folder=folders.root(),
        folder_exists=folders.exists(),
    )
