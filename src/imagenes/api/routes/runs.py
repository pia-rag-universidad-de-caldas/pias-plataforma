"""POST /runs (a run in line: one at a time), GET /runs, GET /runs/{id}, DELETE /runs/{id} (out of the line) and
POST /runs/{id}/cancel. A run synchronizes every folder of the pictures with data (domain/plan.py)."""

from dataclasses import replace
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response, status

from common.clock import now
from imagenes.adapters import MISSING, HttpSession
from imagenes.api.dependencies import Courses, Disk, Encoding, Images, Queue, Registry, Settings, StoredRuns
from imagenes.api.history import save, stored_run, stored_runs
from imagenes.api.responses import DOWN, INVALID, error
from imagenes.api.schemas import NewRun
from imagenes.api.work_queue import LINE_FULL
from imagenes.api.worker import launch
from imagenes.config import MODEL
from imagenes.domain import ImageRunner, RunEvents
from imagenes.models import (
    ImageError,
    ImageFailure,
    ImageRun,
    Plan,
    RunProgress,
    RunRequest,
    RunStatus,
    UpstreamDown,
)

router = APIRouter(prefix="/runs", tags=["runs"])
SIMULATION = "simulation"  # the id of what a simulation answers: nothing was queued nor stored


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    responses=DOWN
    | INVALID
    | error(409, "the line is full")
    | {200: {"model": ImageRun, "description": "simulate: what it would do, nothing stored"}},
)
def start_run(
    settings: Settings,
    registry: Registry,
    queue: Queue,
    encoder: Encoding,
    disk: Disk,
    source: Courses,
    images: Images,
    new: NewRun,
    response: Response,
) -> ImageRun:
    """Puts a run in line and answers at once (`queued` if another one is running); follow it with GET /runs/{id} or
    GET /processes. It synchronizes the folders with data: a new or changed picture is embedded (its IMAGEN, its
    ILUSTRA to the course of its folder and that course's PERTENECE to its PIAA), one that didn't change is
    `unchanged` (`force` embeds it again) and one that left every folder is removed. A picture that can't be read
    fails alone (`failures`); `unknown_folders` are folders that are no course data knows."""
    if not encoder.available() and not new.simulate:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MISSING)
    if queue.full and not new.simulate:
        raise HTTPException(status.HTTP_409_CONFLICT, LINE_FULL)
    request = RunRequest(new.simulate, new.force)
    run = ImageRun(uuid4().hex[:12], RunStatus.QUEUED, now(), MODEL, new.simulate, new.force)
    if new.simulate:  # synchronous: it lists and hashes every picture, but calculates and writes nothing
        response.status_code = status.HTTP_200_OK
        found: list[ImageRun] = [run]

        def planned(plan: Plan) -> None:
            found[0] = replace(found[0], courses=[c.id for c in plan.courses], unknown_folders=list(plan.unknown))

        failures: list[ImageFailure] = []
        events = RunEvents(failure=failures.append, planned=planned)
        progress = ImageRunner.run(disk, images, source, encoder, request, events)
        return replace(
            found[0], id=SIMULATION, status=RunStatus.FINISHED, finished=now(), progress=progress, failures=failures
        )
    registry.add(run)

    def work(session: HttpSession, events: RunEvents) -> RunProgress:
        return ImageRunner.run(disk, session.images, session.courses, encoder, request, events)

    launch(queue, registry, run.id, settings.session, work)
    return registry.get(run.id) or run


@router.get("", responses=DOWN)
def list_runs(registry: Registry, stored: StoredRuns) -> list[ImageRun]:
    """Every run, past server sessions included, newest first. If data doesn't answer, those of this session."""
    live = registry.all()
    known = {run.id for run in live}
    try:
        past = [run for run in stored_runs(stored) if run.id not in known]
    except (UpstreamDown, ImageError):
        return live
    return sorted([*live, *past], key=lambda run: run.requested, reverse=True)


@router.get("/{id}", responses=DOWN | error(404, "no run with that id"))
def read_run(registry: Registry, stored: StoredRuns, id: str) -> ImageRun:
    run = registry.get(id) or stored_run(stored, id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"there is no run with id {id!r}")
    return run


@router.delete(
    "/{id}",
    responses=error(404, "no run with that id in this session") | error(409, "it isn't waiting in line"),
)
def cancel_run(registry: Registry, queue: Queue, stored: StoredRuns, id: str) -> ImageRun:
    """Takes a queued run out of the line; one that runs or ended stays as it is."""
    run = registry.get(id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"there is no run with id {id!r} in this session")
    if not queue.cancel(id):
        raise HTTPException(status.HTTP_409_CONFLICT, f"the run {id!r} isn't waiting in line: it is {run.status}")
    registry.cancel(id)
    cancelled = registry.get(id) or run
    save(stored, cancelled)
    registry.on_done()
    return cancelled


@router.post(
    "/{id}/cancel",
    responses=error(404, "no run with that id in this session") | error(409, "the run already ended"),
)
def stop_run(registry: Registry, queue: Queue, stored: StoredRuns, id: str) -> ImageRun:
    """Cancels a run: one in line leaves it (`cancelled`, as DELETE); one that runs finishes the batch of pictures it
    is on and ends `cancelled`, keeping what it wrote (`cancel_requested` until then). The next run goes on from there:
    what it wrote is `unchanged`."""
    run = registry.get(id)
    if run is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"there is no run with id {id!r} in this session")
    if queue.cancel(id):
        registry.cancel(id)
        cancelled = registry.get(id) or run
        save(stored, cancelled)
        registry.on_done()
        return cancelled
    asked = registry.request_cancel(id)
    if asked is None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"the run {id!r} already ended: it is {run.status}")
    return asked
