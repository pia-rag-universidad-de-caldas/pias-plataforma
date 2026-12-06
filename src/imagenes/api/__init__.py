"""imagenes HTTP API (FastAPI, feature 064), mounted by server at /imagenes.

Presentation layer: builds the adapters behind the ports and calls the domain. Routes live in routes/, one per file,
registered in routes.ROUTERS.
"""

from .app import create_app
from .dependencies import ApiSettings

__all__ = ["ApiSettings", "create_app"]
