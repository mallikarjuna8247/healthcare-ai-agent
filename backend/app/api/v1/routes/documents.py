
"""Document management endpoints."""

from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.document import Document, DocumentStatus
from app.models.user import User
from app.schemas.document import DocumentResponse, DocumentStatusResponse
from app.security.auth import get_current_active_user
from app.tasks.document_tasks import process_document_task

router = APIRouter()

UPLOAD_ROOT = Path("/app/uploads")
MAX_FILE_SIZE = 50 * 1024 * 1024

ALLOWED_FILE_TYPES = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    },
    ".txt": {"text/plain"},
    ".csv": {"text/csv", "application/csv", "application/vnd.ms-excel"},
}




@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    current_user: Annotated[User, Depends(get_current_active_user)],
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Save an uploaded document and enqueue background processing."""

    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    # Normalize Windows and Linux path separators before extracting the name.
    safe_filename = file.filename.replace("\\", "/").rsplit("/", 1)[-1].strip()

    if not safe_filename or safe_filename in {".", ".."}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename",
        )

    extension = Path(safe_filename).suffix.lower()
    allowed_mime_types = ALLOWED_FILE_TYPES.get(extension)

    if not allowed_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Supported formats: PDF, DOCX, TXT and CSV",
        )

    content_type = (file.content_type or "").lower().split(";")[0].strip()

    if content_type not in allowed_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported content type for {extension} files",
        )

    document_id = uuid4()
    user_upload_dir = UPLOAD_ROOT / str(current_user.id)
    user_upload_dir.mkdir(parents=True, exist_ok=True)

    # Keep the stored filename within the database's 255-character limit.
    safe_filename = safe_filename[:210]
    stored_filename = f"{document_id}_{safe_filename}"
    file_path = user_upload_dir / stored_filename

    file_size = 0

    try:
        with file_path.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Maximum upload size is 50 MB",
                    )

                destination.write(chunk)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded file is empty",
            )

    except Exception:
        file_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    document = Document(
        id=document_id,
        uploaded_by_user_id=current_user.id,
        organization_id=current_user.organization_id,
        filename=stored_filename,
        original_filename=safe_filename,
        content_type=content_type,
        file_size=file_size,
        storage_path=str(file_path.resolve()),
        status=DocumentStatus.UPLOADED,
    )

    try:
        db.add(document)
        await db.commit()
        await db.refresh(document)
    except Exception:
        await db.rollback()
        file_path.unlink(missing_ok=True)
        raise

    # Enqueue only after the database record has been committed.
    try:
        process_document_task.delay(
            str(document.id),
            str(file_path.resolve()),
            content_type,
        )
    except Exception as exc:
        document.status = DocumentStatus.FAILED
        document.error_message = f"Unable to queue document processing: {exc}"
        await db.commit()
        await db.refresh(document)

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document saved, but processing could not be queued",
        ) from exc

    return DocumentResponse.model_validate(document)



@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status_filter: DocumentStatus | None = Query(None, alias="status"),
):
    query = select(Document).where(Document.uploaded_by_user_id == current_user.id)
    if status_filter:
        query = query.where(Document.status == status_filter)
    query = query.order_by(Document.created_at.desc()).offset(skip).limit(limit)
    result = await db.execute(query)
    documents = result.scalars().all()
    return [DocumentResponse.model_validate(d) for d in documents]


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document)
        .where(Document.id == document_id)
        .where(Document.uploaded_by_user_id == current_user.id)
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return DocumentResponse.model_validate(document)


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document)
        .where(Document.id == document_id)
        .where(Document.uploaded_by_user_id == current_user.id)
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    progress_map = {
        DocumentStatus.UPLOADED: 0.1,
        DocumentStatus.PROCESSING: 0.3,
        DocumentStatus.CHUNKED: 0.5,
        DocumentStatus.EMBEDDED: 0.8,
        DocumentStatus.COMPLETED: 1.0,
        DocumentStatus.FAILED: 0.0,
    }
    return DocumentStatusResponse(
        id=document.id,
        status=document.status.value,
        chunk_count=document.chunk_count,
        embedded_count=document.embedded_count,
        error_message=document.error_message,
        progress=progress_map.get(document.status, 0.0),
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document)
        .where(Document.id == document_id)
        .where(Document.uploaded_by_user_id == current_user.id)
    )
    document = result.scalar_one_or_none()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    await db.delete(document)
    await db.commit()