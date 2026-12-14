"""Celery tasks for document processing."""
import asyncio
import os
from uuid import UUID
from pathlib import Path

from celery import shared_task
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from celery.signals import worker_process_shutdown

from app.db.session import AsyncSessionLocal
from app.models.document import Document, DocumentStatus
from app.services.document_processor import DocumentProcessor

# Maintain one event loop per Celery worker process.
# The loop is created lazily, after the worker forks.
_worker_loop = None
_worker_loop_pid = None


def run_async(coro):
    """Execute an async coroutine on the worker's persistent event loop."""
    global _worker_loop, _worker_loop_pid

    current_pid = os.getpid()

    if (
        _worker_loop is None
        or _worker_loop.is_closed()
        or _worker_loop_pid != current_pid
    ):
        _worker_loop = asyncio.new_event_loop()
        _worker_loop_pid = current_pid

    asyncio.set_event_loop(_worker_loop)
    return _worker_loop.run_until_complete(coro)

async def _shutdown_async_resources():
    """Close async resources before the worker event loop shuts down."""
    from app.db.session import engine
    from app.services.embedding import get_embedding_service

    try:
        if get_embedding_service.cache_info().currsize:
            embedding_service = get_embedding_service()
            async_client = getattr(
                embedding_service.embeddings,
                "_async_client",
                None,
            )

            if async_client is not None:
                await async_client.close()
    finally:
        get_embedding_service.cache_clear()
        await engine.dispose()


@worker_process_shutdown.connect
def close_worker_resources(**kwargs):
    """Clean up async resources when a Celery worker child exits."""
    global _worker_loop, _worker_loop_pid

    if _worker_loop is None or _worker_loop.is_closed():
        return

    loop = _worker_loop

    try:
        run_async(_shutdown_async_resources())
    except Exception:
        import logging
        logging.getLogger(__name__).exception(
            "Failed to clean up Celery worker resources"
        )
    finally:
        loop.close()
        _worker_loop = None
        _worker_loop_pid = None
        asyncio.set_event_loop(None)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_document_task(self, document_id: str, storage_path: str, content_type: str):
    """Process a document from shared storage: extract, chunk, embed, store."""

    async def _process():
        try:
            document_uuid = UUID(document_id)

            upload_root = Path("/app/uploads").resolve()
            file_path = Path(storage_path).resolve()

            # Prevent reading files outside the shared upload directory.
            if not file_path.is_relative_to(upload_root):
                raise ValueError("Invalid document storage path")

            if not file_path.is_file():
                raise FileNotFoundError(
                    f"Document file not found: {file_path}"
                )

            file_content = file_path.read_bytes()

            processor = DocumentProcessor()
            return await processor.process_document(
                document_id=document_uuid,
                file_content=file_content,
                content_type=content_type,
            )

        except Exception as exc:
            await _mark_failed(document_id, str(exc))
            raise

    try:
        return run_async(_process())
    except Exception as exc:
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

    return run_async(_cleanup())


@shared_task
def retry_failed_documents():
    """Retry processing failed documents."""

    async def _retry():
        upload_root = Path("/app/uploads").resolve()
        tasks_to_enqueue = []

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Document).where(
                    Document.status == DocumentStatus.FAILED
                )
            )
            documents = result.scalars().all()

            for doc in documents:
                file_path = Path(doc.storage_path).resolve()

                # Validate that the file is inside the upload directory.
                if not file_path.is_relative_to(upload_root):
                    continue

                # Do not retry if the original file is missing.
                if not file_path.is_file():
                    continue

                doc.status = DocumentStatus.UPLOADED
                doc.error_message = None

                tasks_to_enqueue.append(
                    (
                        str(doc.id),
                        doc.storage_path,
                        doc.content_type,
                    )
                )

            await session.commit()

        # Enqueue only after the database transaction succeeds.
        for document_id, storage_path, content_type in tasks_to_enqueue:
            process_document_task.delay(
                document_id,
                storage_path,
                content_type,
            )

        return len(tasks_to_enqueue)

    return run_async(_retry())


@shared_task(bind=True)
def batch_ingest_documents(self, file_paths: list[str], user_id: str, organization_id: str | None = None):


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

    return run_async(_batch_ingest())