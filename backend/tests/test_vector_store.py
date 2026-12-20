
import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.services.vector_store import VectorStoreService
from app.models.document import DocumentStatus


@pytest.mark.asyncio
async def test_add_chunks_rejects_embedding_count_mismatch():

    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_documents = AsyncMock(
        return_value=[[0.1] * 1024]
    )

    chunks = [
        {
            "content": "Patient medical history information " * 10,
            "chunk_index": 0,
            "token_count": 50,
            "metadata": {},
        },
        {
            "content": "Patient diagnosis and treatment information " * 10,
            "chunk_index": 1,
            "token_count": 50,
            "metadata": {},
        },
    ]

    with pytest.raises(
        ValueError,
        match="Embedding count mismatch",
    ):
        await service.add_chunks(
            document_id=uuid4(),
            chunks=chunks,
        )



@pytest.mark.asyncio
async def test_add_chunks_returns_zero_for_empty_chunks():
    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_documents = AsyncMock()

    result = await service.add_chunks(
        document_id=uuid4(),
        chunks=[],
    )

    assert result == 0
    service.embedding_service.embed_documents.assert_not_called()


@pytest.mark.asyncio
async def test_add_chunks_propagates_embedding_failure():
    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_documents = AsyncMock(
        side_effect=RuntimeError("Embedding provider unavailable")
    )

    chunks = [
        {
            "content": "Patient medical history " * 10,
            "chunk_index": 0,
            "token_count": 30,
            "metadata": {},
        }
    ]

    with pytest.raises(
        RuntimeError,
        match="Embedding provider unavailable",
    ):
        await service.add_chunks(uuid4(), chunks)


@pytest.mark.asyncio
async def test_add_chunks_successfully_inserts_chunks():
    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_documents = AsyncMock(
        return_value=[
            [0.1] * 1024,
            [0.2] * 1024,
        ]
    )

    mock_session = MagicMock()
    mock_session.add = MagicMock()

    chunks = [
        {
            "content": "Patient medical history " * 10,
            "chunk_index": 0,
            "token_count": 30,
            "metadata": {"specialty": "cardiology"},
        },
        {
            "content": "Patient diagnosis information " * 10,
            "chunk_index": 1,
            "token_count": 30,
            "metadata": {"specialty": "neurology"},
        },
    ]

    document_id = uuid4()

    result = await service.add_chunks(
        document_id=document_id,
        chunks=chunks,
        session=mock_session,
    )

    assert result == 2
    assert mock_session.add.call_count == 2

    inserted_chunks = [
        call.args[0]
        for call in mock_session.add.call_args_list
    ]

    assert inserted_chunks[0].document_id == document_id
    assert inserted_chunks[0].chunk_index == 0
    assert inserted_chunks[0].meta == {"specialty": "cardiology"}

    assert inserted_chunks[1].chunk_index == 1
    assert inserted_chunks[1].meta == {"specialty": "neurology"}


@pytest.mark.asyncio
async def test_add_chunks_does_not_insert_on_embedding_mismatch():
    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_documents = AsyncMock(
        return_value=[[0.1] * 1024]
    )

    mock_session = MagicMock()

    chunks = [
        {
            "content": "Patient medical history " * 10,
            "chunk_index": 0,
            "token_count": 30,
            "metadata": {},
        },
        {
            "content": "Patient diagnosis information " * 10,
            "chunk_index": 1,
            "token_count": 30,
            "metadata": {},
        },
    ]

    with pytest.raises(ValueError, match="Embedding count mismatch"):
        await service.add_chunks(
            document_id=uuid4(),
            chunks=chunks,
            session=mock_session,
        )

    mock_session.add.assert_not_called()



from unittest.mock import patch, AsyncMock, MagicMock
from uuid import uuid4

@pytest.mark.asyncio
async def test_similarity_search_returns_results():

    service = VectorStoreService()
    patient_id = uuid4()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_query = AsyncMock(
        return_value=[0.1] * 1024
    )

    mock_row = MagicMock()
    mock_row.chunk_id = uuid4()
    mock_row.document_id = uuid4()
    mock_row.content = "Patient medical history"
    mock_row.token_count = 20
    mock_row.chunk_metadata = {"specialty": "cardiology"}
    mock_row.filename = "patient_report.pdf"
    mock_row.document_type = "medical_report"
    mock_row.specialty = "cardiology"
    mock_row.language = "en"
    mock_row.similarity_score = 0.95

    mock_result = MagicMock()
    mock_result.fetchall.return_value = [mock_row]

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(return_value=mock_result)

    mock_context = MagicMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=None)

    with patch(
        "app.services.vector_store.AsyncSessionLocal",
        return_value=mock_context,
    ):
        results = await service.similarity_search(
            query="What is the patient's medical history?",
            patient_id=patient_id,
        )

    assert len(results) == 1
    assert results[0]["content"] == "Patient medical history"
    assert results[0]["filename"] == "patient_report.pdf"
    assert results[0]["similarity_score"] == 0.95

    service.embedding_service.embed_query.assert_awaited_once()


@pytest.mark.asyncio
async def test_similarity_search_returns_empty_list():

    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_query = AsyncMock(
        return_value=[0.1] * 1024
    )

    mock_result = MagicMock()
    mock_result.fetchall.return_value = []
    patient_id = uuid4()

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(return_value=mock_result)

    mock_context = MagicMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=None)

    with patch(
        "app.services.vector_store.AsyncSessionLocal",
        return_value=mock_context,
    ):
        results = await service.similarity_search(
            query="Unknown medical condition",
            patient_id=patient_id,
        )

    assert results == []


@pytest.mark.asyncio
async def test_similarity_search_applies_filters():

    service = VectorStoreService()
    patient_id = uuid4()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_query = AsyncMock(
        return_value=[0.1] * 1024
    )

    mock_result = MagicMock()
    mock_result.fetchall.return_value = []

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(return_value=mock_result)

    mock_context = MagicMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=None)

    organization_id = uuid4()

    with patch(
        "app.services.vector_store.AsyncSessionLocal",
        return_value=mock_context,
    ):
        await service.similarity_search(
            query="cardiology report",
            k=10,
            document_type="medical_report",
            specialty="cardiology",
            organization_id=organization_id,
            patient_id=patient_id,
        )

    executed_query = mock_session.execute.call_args

    sql_query = str(executed_query.args[0])
    params = executed_query.args[1]

    assert "d.document_type = :document_type" in sql_query
    assert "d.specialty = :specialty" in sql_query
    assert "d.patient_id = :patient_id" in sql_query
    assert "d.organization_id IS NOT DISTINCT FROM :organization_id" in sql_query

    assert params["patient_id"] == str(patient_id)
    assert params["organization_id"] == str(organization_id)
    assert params["document_type"] == "medical_report"
    assert params["specialty"] == "cardiology"
    assert params["k"] == 10

    params = executed_query.args[1]

    assert params["k"] == 10
    assert params["document_type"] == "medical_report"
    assert params["specialty"] == "cardiology"
    assert params["organization_id"] == str(organization_id)
    assert "d.patient_id = :patient_id" in sql_query
    assert "d.organization_id IS NOT DISTINCT FROM :organization_id" in sql_query

    assert params["patient_id"] == str(patient_id)



@pytest.mark.asyncio
async def test_delete_document_chunks():

    service = VectorStoreService()
    document_id = uuid4()

    chunk1 = MagicMock()
    chunk2 = MagicMock()

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [
        chunk1,
        chunk2,
    ]

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.delete = AsyncMock()
    mock_session.commit = AsyncMock()

    mock_context = MagicMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=None)

    with patch(
        "app.services.vector_store.AsyncSessionLocal",
        return_value=mock_context,
    ):
        result = await service.delete_document_chunks(document_id)

    assert result == 2
    assert mock_session.delete.await_count == 2
    mock_session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_document_chunks_returns_zero():

    service = VectorStoreService()

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.commit = AsyncMock()

    mock_context = MagicMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=None)

    with patch(
        "app.services.vector_store.AsyncSessionLocal",
        return_value=mock_context,
    ):
        result = await service.delete_document_chunks(uuid4())

    assert result == 0
    mock_session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_get_document_chunk_count():

    service = VectorStoreService()

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [
        MagicMock(),
        MagicMock(),
        MagicMock(),
    ]

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(return_value=mock_result)

    mock_context = MagicMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=None)

    with patch(
        "app.services.vector_store.AsyncSessionLocal",
        return_value=mock_context,
    ):
        result = await service.get_document_chunk_count(uuid4())

    assert result == 3


@pytest.mark.asyncio
async def test_update_document_progress():

    service = VectorStoreService()

    document = MagicMock()
    document.chunk_count = 0
    document.embedded_count = 0
    document.status = None

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = document

    mock_session = MagicMock()
    mock_session.execute = AsyncMock(return_value=mock_result)
    mock_session.commit = AsyncMock()

    mock_context = MagicMock()
    mock_context.__aenter__ = AsyncMock(return_value=mock_session)
    mock_context.__aexit__ = AsyncMock(return_value=None)

    with patch(
        "app.services.vector_store.AsyncSessionLocal",
        return_value=mock_context,
    ):
        await service.update_document_progress(
            document_id=uuid4(),
            chunk_count=10,
            embedded_count=10,
            status=DocumentStatus.COMPLETED,
        )

    assert document.chunk_count == 10
    assert document.embedded_count == 10
    assert document.status == DocumentStatus.COMPLETED
    mock_session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_similarity_search_requires_patient_id():
    service = VectorStoreService()

    service.embedding_service = MagicMock()
    service.embedding_service.embed_query = AsyncMock()

    with pytest.raises(ValueError, match="Patient context is required"):
        await service.similarity_search(
            query="Find patient medical information",
        )

    service.embedding_service.embed_query.assert_not_called()



