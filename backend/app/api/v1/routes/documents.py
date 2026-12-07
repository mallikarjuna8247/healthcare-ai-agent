"""Document management endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.document import Document, DocumentStatus
from app.models.user import User
from app.schemas.document import DocumentResponse, DocumentStatusResponse, DocumentUpload
from app.security.auth import get_current_active_user

router = APIRouter()


@router.post("/upload-url", response_model=DocumentUpload)
async def get_upload_url(
    filename: str = Query(..., max_length=255),
    content_type: str = Query(..., max_length=100),
    file_size: int = Query(..., gt=0, le=50 * 1024 * 1024),  # 50MB max
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    """Get a pre-signed URL for document upload."""
    # In production, this would generate an S3 pre-signed URL
    # For now, return a placeholder

    import uuid
    document_id = uuid.uuid4()

    # Create document record with uploaded status
    document = Document(
        id=document_id,
        uploaded_by_user_id=current_user.id,
        organization_id=current_user.organization_id,
        filename=f"{document_id}_{filename}",
        original_filename=filename,
        content_type=content_type,
        file_size=file_size,
        storage_path=f"uploads/{current_user.id}/{document_id}_{filename}",
        status=DocumentStatus.UPLOADED,
    )

    db.add(document)
    await db.commit()

    # In production: return S3 pre-signed URL
    # upload_url = generate_presigned_url(document.storage_path)

    return DocumentUpload(
        upload_url=f"/api/v1/documents/{document_id}/upload",  # Placeholder
        document_id=document_id,
        expires_in=3600,
    )


@router.post("/{document_id}/upload", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def confirm_upload(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    """Confirm document upload and trigger processing."""
    result = await db.execute(
        select(Document)
        .where(Document.id == document_id)
        .where(Document.uploaded_by_user_id == current_user.id)
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    if document.status != DocumentStatus.UPLOADED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document already in status: {document.status}",
        )

    # Update status to processing
    document.status = DocumentStatus.PROCESSING
    await db.commit()
    await db.refresh(document)

    # In production: trigger async processing task (Celery, background task, etc.)
    # process_document.delay(document_id)

    return DocumentResponse.model_validate(document)


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(get_current_active_user)],
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status_filter: DocumentStatus | None = Query(None, alias="status"),
):
    """List user's documents."""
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
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    """Get document by ID."""
    result = await db.execute(
        select(Document)
        .where(Document.id == document_id)
        .where(Document.uploaded_by_user_id == current_user.id)
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return DocumentResponse.model_validate(document)


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    """Get document processing status."""
    result = await db.execute(
        select(Document)
        .where(Document.id == document_id)
        .where(Document.uploaded_by_user_id == current_user.id)
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # Calculate progress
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
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(get_current_active_user)],
):
    """Delete a document."""
    result = await db.execute(
        select(Document)
        .where(Document.id == document_id)
        .where(Document.uploaded_by_user_id == current_user.id)
    )
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # In production: also delete from S3 and vector store

    await db.delete(document)
    await db.commit()