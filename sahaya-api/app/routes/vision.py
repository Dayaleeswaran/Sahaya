from base64 import b64encode
from contextlib import asynccontextmanager

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from python_multipart.exceptions import MultipartParseError
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.services.vision import check_documents, explain_letter
from app.services.vision.errors import VisionError
from app.services.vision.workflow import MAX_IMAGE_BYTES, MAX_IMAGES, create_pdf, options

router = APIRouter(prefix="/api/vision", tags=["vision"])
_MAX_BODY = MAX_IMAGE_BYTES * MAX_IMAGES + 64 * 1024
_NO_STORE = {"Cache-Control": "no-store"}


class _LimitExceeded(MultiPartException):
    pass


class _MemoryMultipart(MultiPartParser):
    # Starlette otherwise rolls files larger than 1 MB onto disk.
    spool_max_size = _MAX_BODY


async def _bounded_stream(request: Request, max_files: int):
    total = 0
    limit = MAX_IMAGE_BYTES * max_files + 64 * 1024
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise _LimitExceeded("Upload exceeds the total size limit.")
        yield chunk


@asynccontextmanager
async def _image_form(request: Request, max_files: int):
    if request.headers.get("content-type", "").split(";", 1)[0].lower() != "multipart/form-data":
        raise HTTPException(415, "Upload images using multipart/form-data.")
    parser = _MemoryMultipart(request.headers, _bounded_stream(request, max_files), max_files=max_files,
                              max_fields=2, max_part_size=1024)
    try:
        form = await parser.parse()
    except _LimitExceeded as error:
        raise HTTPException(413, str(error)) from None
    except (MultiPartException, MultipartParseError):
        raise HTTPException(400, "The upload is invalid or has too many files.") from None
    try:
        uploads = form.getlist("images")
        if not uploads or any(not isinstance(upload, UploadFile) for upload in uploads):
            raise HTTPException(422, "Attach photos using the images field.")
        if any(upload.size is None or upload.size > MAX_IMAGE_BYTES for upload in uploads):
            raise HTTPException(413, "Each image must be 5 MB or less.")
        images = [await upload.read() for upload in uploads]
        lang = form.get("lang", "en")
        service_id = form.get("service_id", "")
    finally:
        await form.close()
    if not isinstance(lang, str) or not isinstance(service_id, str):
        raise HTTPException(422, "Choose a language and service using the provided fields.")
    yield images, lang, service_id


class PrefillRequest(BaseModel):
    service_id: str = Field(max_length=60)
    fields: dict[str, str] = Field(min_length=1, max_length=30)


@router.get("/options")
async def vision_options() -> dict:
    return options()


@router.post("/letter")
async def read_letter(request: Request, response: Response) -> dict:
    try:
        async with _image_form(request, 1) as (images, lang, _):
            result = await explain_letter(images[0], lang)
    except VisionError as error:
        raise HTTPException(error.status, str(error), headers=_NO_STORE) from None
    response.headers.update(_NO_STORE)
    return result


@router.post("/check")
async def check_photos(request: Request, response: Response) -> dict:
    try:
        async with _image_form(request, MAX_IMAGES) as (images, lang, service_id):
            result = await check_documents(images, service_id, lang)
    except VisionError as error:
        raise HTTPException(error.status, str(error), headers=_NO_STORE) from None
    response.headers.update(_NO_STORE)
    return result


@router.post("/prefill", response_class=Response)
async def render_form(body: PrefillRequest, request: Request) -> Response:
    try:
        result = await create_pdf(body.service_id, body.fields)
    except VisionError as error:
        raise HTTPException(error.status, str(error), headers=_NO_STORE) from None
    if request.headers.get("accept") == "application/json":
        return JSONResponse(
            {"pdf": b64encode(result.data).decode("ascii"), "filename": result.filename, "kind": result.kind},
            headers=_NO_STORE,
        )
    return Response(
        result.data,
        media_type="application/pdf",
        headers={
            **_NO_STORE,
            "Content-Disposition": f'attachment; filename="{result.filename}"',
            "X-Sahaya-PDF-Kind": result.kind,
        },
    )
