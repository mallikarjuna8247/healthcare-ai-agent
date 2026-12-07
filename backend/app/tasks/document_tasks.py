"""Celery tasks for document processing."""

import base64
from uuid import UUID

from celery import shared_task
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.document import Document, DocumentStatus
from app.services.document_processor import DocumentProcessor


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_document_task(self, document_id: str, file_content_b64: str, content_type: str):
    """Process a document: extract, chunk, embed, store."""
    import asyncio

    async def _process():
        document_uuid = UUID(document_id)
        file_content = base64.b64decode(file_content_b64)

        processor = DocumentProcessor()
        return await processor.process_document(
            document_id=document_uuid,
            file_content=file_content,
            content_type=content_type,
        )

    try:
        return asyncio.run(_process())
    except Exception as exc:
        # Update document status to failed
        asyncio.run(_mark_failed(document_id, str(exc)))
        raise self.retry(exc=exc)


async def _mark_failed(document_id: str, error: str):
    """Mark document as failed."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Document).where(Document.id == UUID(document_id))
        )
        document = result.scalar_one_or_none()
        if document:
            document.status = DocumentStatus.FAILED
            document.error_message = error
            await session.commit()


@shared_task
def cleanup_old_documents(days: int = 90):
    """Clean up old failed/processing documents."""
    import asyncio
    from datetime import datetime, timedelta, timezone

    async def _cleanup():
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Document).where(
                    Document.status.in_([DocumentStatus.FAILED, DocumentStatus.PROCESSING]),
                    Document.created_at < cutoff,
                )
            )
            documents = result.scalars().all()

            for doc in documents:
                await session.delete(doc)

            await session.commit()
            return len(documents)

    return asyncio.run(_cleanup())


@shared_task
def retry_failed_documents():
    """Retry processing failed documents."""
    import asyncio

    async def _retry():
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Document).where(Document.status == DocumentStatus.FAILED)
            )
            documents = result.scalars().all()

            retried = 0
            for doc in documents:
                # Reset status to uploaded for retry
                doc.status = DocumentStatus.UPLOADED
                doc.error_message = None
                await session.commit()

                # Re-queue processing task
                # Note: In production, you'd need the original file content
                # This is a placeholder - implement file retrieval from S3
                retried += 1

            return retried

    return asyncio.run(_retry())


@shared_task(bind=True)
def batch_ingest_documents(self, file_paths: list[str], user_id: str, organization_id: str | None = None):
    """Batch ingest multiple documents."""
    import asyncio

    async def _batch_ingest():
        from app.services.document_processor import process_document_background

        results = []
        for file_path in file_paths:
            try:
                # Read file
                with open(file_path, "rb") as f:
                    content = f.read()

                import mimetypes
                content_type, _ = mimetypes.guess_type(file_path)
                content_type = content_type or "application/octet-stream"

                # Process
                result = await process_document_background(
                    document_id=UUID(user_id),  # This should be a new document ID
                    file_content=content,
                    content_type=content_type,
                )
                results.append({"file": file_path, "status": "success", **result})
            except Exception as e:
                results.append({"file": file_path, "status": "failed", "error": str(e)})

        return results

    return asyncio.run(_batch_ingest())