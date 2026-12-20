
import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.document_processor import DocumentProcessor



def configure_processor(monkeypatch):
    """Mock external embedding and vector-store dependencies."""

    vector_store = MagicMock()
    vector_store.add_chunks = AsyncMock(return_value=1)

    monkeypatch.setattr(
        "app.services.document_processor.VectorStoreService",
        lambda: vector_store,
    )

    monkeypatch.setattr(
        "app.services.document_processor.get_embedding_service",
        lambda: MagicMock(),
    )

    return DocumentProcessor(), vector_store


def configure_processor_session(monkeypatch, db_session):
    """Bind processor sessions to the test transaction."""

    test_session_factory = async_sessionmaker(
        bind=db_session.bind,
        class_=AsyncSession,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    monkeypatch.setattr(
        "app.db.session.AsyncSessionLocal",
        test_session_factory,
    )


async def create_test_document(db_session, patient):
    document = Document(
        id=uuid4(),
        uploaded_by_user_id=patient.id,
        organization_id=patient.organization_id,
        filename="test_report.txt",
        original_filename="test_report.txt",
        content_type="text/plain",
        file_size=500,
        storage_path="/app/uploads/test_report.txt",
        status=DocumentStatus.UPLOADED,
        document_type="medical_report",
        specialty="cardiology",
        language="en",
    )

    db_session.add(document)
    await db_session.flush()

    return document


@pytest.mark.asyncio
async def test_process_document_success(
    db_session,
    patient,
    monkeypatch,
):
    configure_processor_session(monkeypatch, db_session)

    processor, vector_store = configure_processor(monkeypatch)

    document = await create_test_document(db_session, patient)

    file_content = (
        b"Patient medical history, diagnosis, treatment plan, "
        b"clinical observations and recommendations. "
        * 10
    )

    result = await processor.process_document(
        document_id=document.id,
        file_content=file_content,
        content_type="text/plain",
    )

    await db_session.refresh(document)

    assert result["status"] == "completed"
    assert result["document_id"] == str(document.id)

    assert document.status == DocumentStatus.COMPLETED
    assert document.page_count == 1
    assert document.chunk_count == 1
    assert document.embedded_count == 1
    assert document.completed_at is not None
    assert document.error_message is None

    vector_store.add_chunks.assert_awaited_once()


@pytest.mark.asyncio
async def test_process_document_marks_failed_on_extraction_error(
    db_session,
    patient,
    monkeypatch,
):
    configure_processor_session(monkeypatch, db_session)

    processor, vector_store = configure_processor(monkeypatch)

    document = await create_test_document(db_session, patient)

    with pytest.raises(
        ValueError,
        match="Unsupported content type",
    ):
        await processor.process_document(
            document_id=document.id,
            file_content=b"Invalid content",
            content_type="application/octet-stream",
        )

    await db_session.refresh(document)

    assert document.status == DocumentStatus.FAILED
    assert "Unsupported content type" in document.error_message

    vector_store.add_chunks.assert_not_awaited()


@pytest.mark.asyncio
async def test_process_document_raises_when_document_not_found(
    db_session,
    patient,
    monkeypatch,
):
    configure_processor_session(monkeypatch, db_session)

    processor, vector_store = configure_processor(monkeypatch)

    with pytest.raises(ValueError, match="not found"):
        await processor.process_document(
            document_id=uuid4(),
            file_content=b"Some document content",
            content_type="text/plain",
        )

    vector_store.add_chunks.assert_not_awaited()



@pytest.mark.asyncio
async def test_process_document_marks_failed_on_embedding_error(
    db_session,
    patient,
    monkeypatch,
):
    configure_processor_session(monkeypatch, db_session)

    processor, vector_store = configure_processor(monkeypatch)

    vector_store.add_chunks.side_effect = RuntimeError(
        "Embedding provider unavailable"
    )

    document = await create_test_document(db_session, patient)

    file_content = (
        b"Patient medical history and clinical diagnosis. "
        * 10
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding provider unavailable",
    ):
        await processor.process_document(
            document_id=document.id,
            file_content=file_content,
            content_type="text/plain",
        )

    await db_session.refresh(document)

    assert document.status == DocumentStatus.FAILED
    assert "Embedding provider unavailable" in document.error_message
    assert document.chunk_count == 1
    assert document.embedded_count == 0


@pytest.mark.asyncio
async def test_process_document_marks_failed_on_vector_store_error(
    db_session,
    patient,
    monkeypatch,
):
    configure_processor_session(monkeypatch, db_session)

    processor, vector_store = configure_processor(monkeypatch)

    vector_store.add_chunks.side_effect = ValueError(
        "Vector database insertion failed"
    )

    document = await create_test_document(db_session, patient)

    file_content = (
        b"Patient diagnosis, clinical observations and treatment. "
        * 10
    )

    with pytest.raises(
        ValueError,
        match="Vector database insertion failed",
    ):
        await processor.process_document(
            document_id=document.id,
            file_content=file_content,
            content_type="text/plain",
        )

    await db_session.refresh(document)

    assert document.status == DocumentStatus.FAILED
    assert "Vector database insertion failed" in document.error_message
    assert document.chunk_count == 1
    assert document.embedded_count == 0


@pytest.mark.asyncio
async def test_process_document_rolls_back_partial_chunk_inserts(
    db_session, patient, monkeypatch
):
    from sqlalchemy import select

    processor, vector_store = configure_processor(monkeypatch)
    configure_processor_session(monkeypatch, db_session)

    document = await create_test_document(db_session, patient)

    async def add_partial_chunk_then_fail(document_id, chunks, session):
        session.add(
            DocumentChunk(
                document_id=document_id,
                chunk_index=0,
                content="This is a partially inserted medical document chunk.",
                token_count=9,
                embedding=None,
                meta={},
            )
        )

        raise RuntimeError("Database insert failed")

    vector_store.add_chunks.side_effect = add_partial_chunk_then_fail

    with pytest.raises(RuntimeError, match="Database insert failed"):
        await processor.process_document(
            document.id,
            b"This is a sufficiently long medical report for testing transaction rollback.",
            "text/plain",
        )

    # Verify that no partial chunks remain.
    result = await db_session.execute(
        select(DocumentChunk).where(
            DocumentChunk.document_id == document.id
        )
    )
    assert result.scalars().all() == []

    # Verify that the document is marked as failed.
    await db_session.refresh(document)

    assert document.status == DocumentStatus.FAILED
    assert document.error_message == "Database insert failed"

