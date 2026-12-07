"""consultas API routes, one APIRouter per file. To add one: its file here and add it to ROUTERS."""

from fastapi import APIRouter

from .chats import router as chats
from .comparisons import router as comparisons
from .config import router as config
from .health import router as health
from .images import router as images
from .questions import router as questions
from .similar import router as similar
from .targets import router as targets

ROUTERS: list[APIRouter] = [health, questions, images, similar, targets, comparisons, chats, config]

__all__ = ["ROUTERS"]
