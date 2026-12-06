"""The runs of past server sessions (as feature 041): each one is stored in data when it is asked for, when its turn
comes and when it ends, as the JSON GET answers. One still queued or running that this server isn't running was
interrupted."""

import json
import logging
from dataclasses import replace

from fastapi.encoders import jsonable_encoder
from pydantic import TypeAdapter, ValidationError

from imagenes.models import ALIVE, ImageError, ImageRun, RunStatus, RunStore, UpstreamDown

LOG = logging.getLogger(__name__)
_RUN = TypeAdapter(ImageRun)


def detail(run: ImageRun) -> str:
    return json.dumps(jsonable_encoder(run), ensure_ascii=False)


def save(store: RunStore, run: ImageRun) -> None:
    """If data doesn't answer the run goes on: only its record is behind."""
    try:
        store.save(run.id, run.status.value, run.requested, detail(run))
    except (UpstreamDown, ImageError) as error:
        LOG.warning("the imagenes run %s wasn't stored: %s", run.id, error)


def _read(text: str) -> ImageRun | None:
    try:
        run = _RUN.validate_python(json.loads(text))
    except (ValueError, ValidationError):
        return None
    return replace(run, status=RunStatus.INTERRUPTED) if run.status in ALIVE else run


def stored_runs(store: RunStore) -> list[ImageRun]:
    """Newest first. UpstreamDown if data doesn't answer."""
    found = [run for run in (_read(text) for text in store.details()) if run is not None]
    return sorted(found, key=lambda run: run.requested, reverse=True)


def stored_run(store: RunStore, id: str) -> ImageRun | None:
    text = store.detail(id)
    return _read(text) if text is not None else None
