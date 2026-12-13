from fastapi import APIRouter, UploadFile, File, HTTPException
from pathlib import Path
import uuid
import asyncio
import json

from sse_starlette.sse import EventSourceResponse
from app.services.extraction_service import process_invoice
router = APIRouter(prefix="/documents", tags=["Documents"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png"
}

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...)
):

    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type"
        )

    content = await file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Empty file"
        )

    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File exceeds 10 MB limit"
        )

    extension = Path(file.filename).suffix.lower()

    document_id = str(uuid.uuid4())

    file_path = UPLOAD_DIR / f"{document_id}{extension}"

    file_path.write_bytes(content)

    return {
        "document_id": document_id,
        "filename": file.filename,
        "status": "uploaded"
    }
@router.post("/extract/{document_id}")
async def extract_document(document_id: str):
    matching_files = list(UPLOAD_DIR.glob(f"{document_id}.*"))

    if not matching_files:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = matching_files[0]

    try:
        result = process_invoice(str(file_path))
        # result = process_invoice(
            #     file_path,
            #     target_currency="INR",
            #     exchange_rate=83.5
            # )

        print("EXTRACTION RESULT:", result)

        return {
            "document_id": document_id,
            **result
        }

    except Exception as error:
        print("EXTRACTION ERROR:", repr(error))
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )

@router.get("/extract/{document_id}/stream")
async def extract_document_stream(document_id: str):

    matching_files = list(UPLOAD_DIR.glob(f"{document_id}.*"))

    if not matching_files:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    file_path = matching_files[0]

    async def event_generator():

        try:
            # Event 1: Processing started
            yield {
                "event": "status",
                "data": json.dumps({
                    "status": "started",
                    "message": "Invoice processing started"
                })
            }

            # Event 2: Extraction started
            yield {
                "event": "status",
                "data": json.dumps({
                    "status": "extracting",
                    "message": "Extracting invoice information"
                })
            }

            # Run synchronous processing in a worker thread
            result = await asyncio.to_thread(
                process_invoice,
                str(file_path)
            )

            # Event 3: Processing completed
            yield {
                "event": "completed",
                "data": json.dumps({
                    "document_id": document_id,
                    "status": "completed",
                    "result": result
                }, default=str)
            }

        except Exception as error:

            yield {
                "event": "failed",
                "data": json.dumps({
                    "document_id": document_id,
                    "status": "failed",
                    "message": str(error)
                })
            }

    return EventSourceResponse(event_generator())