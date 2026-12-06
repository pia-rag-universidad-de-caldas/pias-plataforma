"""Bodies of the requests and answers (keys in English, like the other modules). A response that already is an
imagenes.models model (ImageRun, Folder, CreatedFolders) is used as it is. An unknown key is a 422, never ignored."""

from dataclasses import dataclass, field
from typing import Annotated, Literal, Self

from pydantic import ConfigDict, Field, model_validator

from imagenes.config import MAX_IMAGES, MAX_TEXT, MAX_TEXTS

STRICT = ConfigDict(extra="forbid")
type ServiceState = Literal["ok", "unavailable"]


@dataclass(frozen=True)
class HealthStatus:
    status: Literal["ok", "degraded"]  # ok if the extra is installed and data answers
    version: str
    model: Literal["installed", "missing"]  # torch, transformers and pillow (the `images` extra): nothing is loaded
    cached: bool  # the model is already downloaded in .cache/imagenes (if not, the first use downloads it)
    data: ServiceState
    folder: str  # the folder of the pictures
    folder_exists: bool  # POST /folders makes it


@dataclass(frozen=True)
class ConfigView:
    """What a run and POST /vectors use: fixed, in config/settings.py."""

    model: str
    dimensions: int
    text_tokens: int  # what SigLIP reads of a text
    index: str  # the IMAGEN index of the model (data's POST /images/search reads it)
    property: str  # embedding_<model>_<dim>
    folder: str
    types: list[str]  # the extensions that are pictures
    max_image_bytes: int


@dataclass(frozen=True)
class NewFolders:
    """Body of POST /folders: the folders of these courses (their names as data has them, or their folded ids), or of
    every course data knows; at most `limit`, those with the most documents first."""

    __pydantic_config__ = STRICT

    courses: list[Annotated[str, Field(min_length=1, max_length=200)]] = field(default_factory=list)
    limit: Annotated[int, Field(ge=1)] | None = None


@dataclass(frozen=True)
class NewRun:
    """Body of POST /runs: every folder is synchronized (there is nothing to choose)."""

    __pydantic_config__ = STRICT

    force: bool = False  # embed again even what didn't change
    simulate: bool = False  # only say what it would do: nothing is calculated nor written


@dataclass(frozen=True)
class NewVectors:
    """Body of POST /vectors: texts or pictures (base64), exactly one of them, into the same space of vectors."""

    __pydantic_config__ = STRICT

    texts: (
        Annotated[
            list[Annotated[str, Field(min_length=1, max_length=MAX_TEXT)]], Field(min_length=1, max_length=MAX_TEXTS)
        ]
        | None
    ) = None
    images: Annotated[list[Annotated[str, Field(min_length=1)]], Field(min_length=1, max_length=MAX_IMAGES)] | None = (
        None
    )

    @model_validator(mode="after")
    def _exactly_one(self) -> Self:
        if (self.texts is None) == (self.images is None):
            raise ValueError("send texts or images: exactly one of them")
        return self


@dataclass(frozen=True)
class MultimodalVectors:
    """The vectors, in the order of what was sent, and the index of the model that calculated them."""

    model: str
    dimensions: int
    index: str  # the IMAGEN index: POST /data/images/search
    property: str
    vectors: list[list[float]]
