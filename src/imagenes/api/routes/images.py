"""GET /images/{id}/file: a stored picture, as a file (for whoever shows the results of a search)."""

from fastapi import APIRouter, HTTPException, Response, status

from imagenes.api.dependencies import Images
from imagenes.api.responses import DOWN, error

router = APIRouter(prefix="/images", tags=["images"])


@router.get(
    "/{id}/file",
    response_class=Response,
    responses=DOWN | error(404, "no picture with that id") | {200: {"content": {"image/*": {}}}},
)
def image_file(images: Images, id: str) -> Response:
    """The picture whose content has that sha256, with its MIME type."""
    found = images.content(id)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"there is no picture {id!r}")
    mime, content = found
    return Response(content, media_type=mime, headers={"Cache-Control": "max-age=3600"})
