"""The thread of a run: its job in the line of WorkQueue, and what it stores and logs.

It makes HTTP requests to the same server (data), so it never runs in the event loop: it gets the queue's thread, and
the server keeps answering (those requests included). It logs paths and counts, never the content of a picture.
"""

import logging
import threading
from collections.abc import Callable

from common.logs import brief
from imagenes.adapters import HttpSession
from imagenes.domain import RunEvents
from imagenes.models import ImageFailure, RunProgress, UpstreamDown

from .history import save
from .registry import RunRegistry
from .work_queue import WorkQueue

LOG = logging.getLogger(__name__)

type Work = Callable[[HttpSession, RunEvents], RunProgress]  # the domain's run, over an open session


def launch(
    queue: WorkQueue, registry: RunRegistry, id: str, open_session: Callable[[], HttpSession], work: Work
) -> None:
    """Puts `id` (already registered) in line; one HTTP session for all of it."""

    def record() -> None:
        current = registry.get(id)
        if current is not None:
            with open_session() as session:
                save(session.runs, current)

    def failed(failure: ImageFailure) -> None:
        LOG.warning("imagenes %s: picture %s failed: %s", id, failure.path, brief(failure.error))
        registry.failure(id, failure)

    def execute() -> None:
        current = registry.get(id)
        if current is None:
            return
        registry.begin(id)
        LOG.info("imagenes run %s started: %s", id, current.model)
        record()
        halted = threading.Event()  # the domain stopped because it was asked to

        def stop() -> bool:
            if registry.stopping(id):
                halted.set()
                return True
            return False

        events = RunEvents(
            lambda p: registry.progress(id, p),
            failed,
            lambda plan: registry.planned(id, plan),
            stop,
        )
        try:
            with open_session() as session:
                progress = work(session, events)
        except UpstreamDown as error:  # the machine, not a picture: nothing more is written
            LOG.error("imagenes %s stopped: %s", id, brief(str(error)))
            registry.finish(id, None, str(error))
        except Exception as error:  # a bug must not leave it "running" forever (and block the next ones)
            LOG.exception("imagenes %s broke", id)
            registry.finish(id, None, f"{type(error).__name__}: {error}")
        else:
            counters = (
                f"embedded={progress.embedded} unchanged={progress.unchanged} removed={progress.removed}"
                f" errors={progress.errors}"
            )
            ended = "cancelled" if halted.is_set() else "finished"
            LOG.info("imagenes %s %s: %s", id, ended, counters)
            registry.finish(id, progress, None, halted.is_set())
        try:
            record()
        finally:
            registry.on_done()

    record()
    queue.submit(id, execute)
