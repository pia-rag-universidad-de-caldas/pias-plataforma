"""RunRegistry: the runs of this server session (in memory, with a lock); the past ones are read from data
(history.py)."""

import threading
from collections.abc import Callable
from dataclasses import replace

from common.clock import now
from imagenes.models import ImageFailure, ImageRun, Plan, RunProgress, RunStatus


class RunRegistry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._runs: dict[str, ImageRun] = {}  # in start order
        self.on_done: Callable[[], None] = lambda: None  # what is stored changed

    def add(self, run: ImageRun) -> None:
        with self._lock:
            self._runs[run.id] = run

    def get(self, id: str) -> ImageRun | None:
        with self._lock:
            return self._runs.get(id)

    def all(self) -> list[ImageRun]:
        """Newest first."""
        with self._lock:
            return list(reversed(self._runs.values()))

    def _change(self, id: str, change: Callable[[ImageRun], ImageRun]) -> None:
        with self._lock:
            if id in self._runs:
                self._runs[id] = change(self._runs[id])

    def begin(self, id: str) -> None:
        self._change(id, lambda r: replace(r, status=RunStatus.RUNNING, started=now()))

    def planned(self, id: str, plan: Plan) -> None:
        courses, unknown = [c.id for c in plan.courses], list(plan.unknown)
        self._change(id, lambda r: replace(r, courses=courses, unknown_folders=unknown))

    def progress(self, id: str, progress: RunProgress) -> None:
        self._change(id, lambda r: replace(r, progress=progress))

    def failure(self, id: str, failure: ImageFailure) -> None:
        self._change(id, lambda r: replace(r, failures=[*r.failures, failure]))

    def request_cancel(self, id: str) -> ImageRun | None:
        """A queued or running one is asked to stop after its current batch; None if it ended."""
        with self._lock:
            run = self._runs.get(id)
            if run is None or run.status not in (RunStatus.QUEUED, RunStatus.RUNNING):
                return None
            self._runs[id] = replace(run, cancel_requested=True)
            return self._runs[id]

    def stopping(self, id: str) -> bool:
        with self._lock:
            run = self._runs.get(id)
            return run is not None and run.cancel_requested

    def finish(self, id: str, progress: RunProgress | None, error: str | None, stopped: bool = False) -> None:
        """`progress` None: the one it had (it stopped in the middle). `stopped`: it was asked to."""
        status = RunStatus.FAILED if error else RunStatus.CANCELLED if stopped else RunStatus.FINISHED
        self._change(
            id, lambda r: replace(r, status=status, finished=now(), progress=progress or r.progress, error=error)
        )

    def cancel(self, id: str) -> None:
        self._change(id, lambda r: replace(r, status=RunStatus.CANCELLED, finished=now()))
