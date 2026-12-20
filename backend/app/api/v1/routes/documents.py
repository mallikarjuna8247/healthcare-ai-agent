
"""Document management endpoints."""

from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from app.models.appointment import Appointment, AppointmentStatus
from app.models.user import User, Role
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

async def validate_document_patient_access(
    current_user: User,
    patient_id: UUID | None,
    db: AsyncSession,
) -> UUID:
    """Validate who the uploaded medical document belongs to."""

    # Patients can upload documents only for themselves.
    if current_user.role == Role.PATIENT:
        if patient_id is not None and patient_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Patients can upload documents only for themselves",
            )

        return current_user.id

    # Doctors must explicitly identify the patient.
    if current_user.role == Role.DOCTOR:
        if patient_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Patient ID is required for doctor uploads",
            )

        if current_user.organization_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Doctor is not associated with an organization",
            )

        # Verify that the target is an active patient in the same organization.
        patient_result = await db.execute(
            select(User.id).where(
                User.id == patient_id,
                User.role == Role.PATIENT,
                User.is_active.is_(True),
                User.organization_id == current_user.organization_id,
            )
        )

        validated_patient_id = patient_result.scalar_one_or_none()

        if validated_patient_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Patient not found",
            )

        # Verify the doctor has an eligible appointment with this patient.
        appointment_result = await db.execute(
            select(Appointment.id).where(
                Appointment.patient_id == patient_id,
                Appointment.doctor_id == current_user.id,
                Appointment.organization_id == current_user.organization_id,
                Appointment.status.in_(
                    [
                        AppointmentStatus.CONFIRMED,
                        AppointmentStatus.COMPLETED,
                    ]
                ),
            ).limit(1)
        )

        if appointment_result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No confirmed or completed appointment exists with this patient",
            )

        return validated_patient_id

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Your role is not authorized to upload patient medical documents",
    )



async def validate_document_view_access(
    document: Document,
    current_user: User,
    db: AsyncSession,
) -> None:
    """Validate whether the current user can view a medical document."""

    # Patients can view their own records, including reports uploaded
    # by an authorized doctor for their patient record.
    if current_user.role == Role.PATIENT:
        if (
            document.patient_id != current_user.id
            and document.uploaded_by_user_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found",
            )
        return

    # Doctors can view documents only for patients they are authorized
    # to access through a confirmed or completed appointment.
    if current_user.role == Role.DOCTOR:
        if document.patient_id is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found",
            )

        if document.organization_id != current_user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found",
            )

        try:
            await validate_document_patient_access(
                current_user=current_user,
                patient_id=document.patient_id,
                db=db,
            )
        except HTTPException as exc:
            if exc.status_code in (
                status.HTTP_403_FORBIDDEN,
                status.HTTP_404_NOT_FOUND,
            ):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Document not found",
                ) from exc
            raise

        return

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Document not found",
    )


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_document(
    current_user: Annotated[User, Depends(get_current_active_user)],
    file: UploadFile = File(...),
    patient_id: UUID | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Save an uploaded document and enqueue background processing."""

    validated_patient_id = await validate_document_patient_access(
        current_user=current_user,
        patient_id=patient_id,
        db=db,
    )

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
        patient_id=validated_patient_id,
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
    if current_user.role == Role.PATIENT:
        query = select(Document).where(
            (
                Document.patient_id == current_user.id
            ) | (
                Document.uploaded_by_user_id == current_user.id
            )
        )

    elif current_user.role == Role.DOCTOR:
        eligible_patient_ids = (
            select(Appointment.patient_id)
            .join(
                User,
                User.id == Appointment.patient_id,
            )
            .where(
                Appointment.doctor_id == current_user.id,
                Appointment.organization_id == current_user.organization_id,
                Appointment.status.in_([
                    AppointmentStatus.CONFIRMED,
                    AppointmentStatus.COMPLETED,
                ]),
                User.role == Role.PATIENT,
                User.is_active.is_(True),
                User.organization_id == current_user.organization_id,
            )
        )

        query = select(Document).where(
            Document.patient_id.in_(eligible_patient_ids),
            Document.organization_id == current_user.organization_id,
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your role cannot access patient documents",
        )

    if status_filter:
        query = query.where(Document.status == status_filter)

    query = (
        query
        .order_by(Document.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    result = await db.execute(query)
    documents = result.scalars().all()

    return [
        DocumentResponse.model_validate(document)
        for document in documents
    ]




@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    await validate_document_view_access(
        document=document,
        current_user=current_user,
        db=db,
    )

    return DocumentResponse.model_validate(document)


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: UUID,
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Document).where(Document.id == document_id)
    )

    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    await validate_document_view_access(
        document=document,
        current_user=current_user,
        db=db,
    )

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