"""ImageRunner: a run synchronizes the folders of the pictures with data (plan.py says what it does).

    courses of data → the plan → the index → the courses (ASIGNATURA, PERTENECE) → what left the folders is removed
    → each new or changed picture: read, embedded (EMBEDDING_BATCH at a time) and written alone (IMAGEN, ILUSTRA)

A bad picture never stops it (ImageError: the disk or the model can't read it, data refused it): it fails alone and
the run goes on. Only the outside does (UpstreamDown: data or the model down). `events.stop` is asked before each
batch: once it says so, the run ends there, keeping what it wrote."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from imagenes.config import EMBEDDING_BATCH, MODEL
from imagenes.models import (
    CourseSource,
    Encoder,
    Folders,
    ImageError,
    ImageFailure,
    ImageStore,
    Plan,
    PlannedImage,
    RunProgress,
    RunRequest,
    UpstreamDown,
    VectorIndexSpec,
)

from .courses import courses
from .graph import course_batch, image_batch
from .indexes import image_index
from .plan import plan


def _ignore(_: object) -> None:
    pass


@dataclass(frozen=True)
class RunEvents:
    """What a run tells whoever runs it, as it goes (the registry, the log): the domain itself never logs."""

    progress: Callable[[RunProgress], None] = _ignore  # after each batch
    failure: Callable[[ImageFailure], None] = _ignore  # a picture failed
    planned: Callable[[Plan], None] = _ignore  # what it is going to do, before it writes anything
    stop: Callable[[], bool] = lambda: False  # asked before each batch: True ends the run there


def vectors(encoder: Encoder, contents: Sequence[bytes]) -> list[list[float] | ImageError]:
    """The vector of each picture, in order; an ImageError for one the model can't read. A batch with a bad picture
    is tried again one at a time, to know which."""
    if not contents:
        return []
    try:
        return list(encoder.images(contents))
    except ImageError as error:
        if len(contents) == 1:
            return [error]
    found: list[list[float] | ImageError] = []
    for content in contents:
        try:
            found += encoder.images([content])
        except ImageError as error:
            found.append(error)
    return found


class ImageRunner:
    @staticmethod
    def run(
        folders: Folders,
        store: ImageStore,
        source: CourseSource,
        encoder: Encoder,
        request: RunRequest,
        events: RunEvents | None = None,
        model: str = MODEL,
    ) -> RunProgress:
        """UpstreamDown goes through: whoever runs it marks the run as failed. With `simulate`, the plan is counted
        (what it would embed and remove) and nothing is calculated nor written."""
        events = events or RunEvents()
        planned = plan(folders.images(), store.stored(), courses(source.courses()), model, request.force)
        events.planned(planned)
        for failure in planned.rejected:
            events.failure(failure)
        progress = RunProgress(total=planned.total, unchanged=len(planned.unchanged), errors=len(planned.rejected))
        if request.simulate:
            return replace(progress, embedded=len(planned.embed), removed=len(planned.remove))
        index = image_index(model)
        store.ensure_index(index)  # idempotent: before any vector
        if planned.courses:
            try:
                store.save(course_batch(planned.courses))
            except ImageError as error:  # data refusing the courses refuses every picture: the machine's
                raise UpstreamDown(f"data refused the courses: {error}") from error
        removed = sum(1 for id in planned.remove if store.delete(id))
        progress = replace(progress, removed=removed)
        events.progress(progress)
        for start in range(0, len(planned.embed), EMBEDDING_BATCH):
            if events.stop():
                break
            batch = planned.embed[start : start + EMBEDDING_BATCH]
            progress = ImageRunner._batch(folders, store, encoder, model, index, batch, progress, events)
            events.progress(progress)
        return progress

    @staticmethod
    def _batch(
        folders: Folders,
        store: ImageStore,
        encoder: Encoder,
        model: str,
        index: VectorIndexSpec,
        images: Sequence[PlannedImage],
        progress: RunProgress,
        events: RunEvents,
    ) -> RunProgress:
        read: list[tuple[PlannedImage, bytes]] = []
        failed = 0
        for image in images:
            try:
                read.append((image, folders.read(image.path)))
            except ImageError as error:
                events.failure(ImageFailure(image.path, str(error)))
                failed += 1
        written = 0
        for (image, content), vector in zip(read, vectors(encoder, [c for _, c in read]), strict=True):
            if isinstance(vector, ImageError):
                events.failure(ImageFailure(image.path, str(vector)))
                failed += 1
                continue
            if len(vector) != index.dimensions:
                raise UpstreamDown(f"the model gave {len(vector)} values, not the {index.dimensions} of {index.name}")
            try:
                if image.replaces:  # its courses or description changed: its old ILUSTRA go with it
                    store.delete(image.id)
                store.save(image_batch(image, content, vector, model, index.property))
            except ImageError as error:
                events.failure(ImageFailure(image.path, str(error)))
                failed += 1
                continue
            written += 1
        return replace(progress, embedded=progress.embedded + written, errors=progress.errors + failed)
