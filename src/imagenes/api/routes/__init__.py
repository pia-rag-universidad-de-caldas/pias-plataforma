"""imagenes API routes, one APIRouter per file. To add one: its file here and add it to ROUTERS."""

from fastapi import APIRouter

from .config import router as config
from .folders import router as folders
from .health import router as health
from .images import router as images
from .runs import router as runs
from .vectors import router as vectors

ROUTERS: list[APIRouter] = [health, config, folders, runs, vectors, images]

__all__ = ["ROUTERS"]
