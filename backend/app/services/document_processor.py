"""Document processing service for RAG ingestion."""

import io
import uuid
from typing import Any
from uuid import UUID
from sqlalchemy import select

import pypdf
from docx import Document as DocxDocument

from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.embedding import get_embedding_service
from app.services.vector_store import VectorStoreService


class DocumentProcessor:
    """Service for processing documents into chunks and embeddings."""

    def __init__(self):
        self.vector_store = VectorStoreService()
        self.embedding_service = get_embedding_service()

        # Chunking configuration
        self.chunk_size = 1000  # tokens
        self.chunk_overlap = 200  # tokens

    def extract_text_from_pdf(self, file_content: bytes) -> tuple[str, int]:
        """Extract text from PDF bytes."""
        pdf_file = io.BytesIO(file_content)
        reader = pypdf.PdfReader(pdf_file)

        text_parts = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)

        full_text = "\n\n".join(text_parts)
        page_count = len(reader.pages)

        return full_text, page_count

    def extract_text_from_docx(self, file_content: bytes) -> tuple[str, int]:
        """Extract text from DOCX bytes."""
        docx_file = io.BytesIO(file_content)
        doc = DocxDocument(docx_file)

        text_parts = []
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)

        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text for cell in row.cells)
                if row_text.strip():
                    text_parts.append(row_text)

        full_text = "\n\n".join(text_parts)
        # Approximate page count
        page_count = max(1, len(full_text) // 3000)

        return full_text, page_count

    def extract_text(self, file_content: bytes, content_type: str) -> tuple[str, int]:
        """Extract text based on content type."""
        if content_type == "application/pdf":
            return self.extract_text_from_pdf(file_content)
        elif content_type in [
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "application/msword",
        ]:
            return self.extract_text_from_docx(file_content)
        elif content_type.startswith("text/"):
            return file_content.decode("utf-8"), 1
        else:
            raise ValueError(f"Unsupported content type: {content_type}")

    def chunk_text(self, text: str, metadata: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """Split text into overlapping chunks."""
        if metadata is None:
            metadata = {}

        # Simple token-based chunking (approximate)
        words = text.split()
        chunks = []

        for i in range(0, len(words), self.chunk_size - self.chunk_overlap):
            chunk_words = words[i:i + self.chunk_size]
            chunk_text = " ".join(chunk_words)

            if len(chunk_text.strip()) < 50:  # Skip very small chunks
                continue

            chunk_metadata = metadata.copy()
            chunk_metadata.update({
                "chunk_index": len(chunks),
                "start_word": i,
                "end_word": min(i + self.chunk_size, len(words)),
            })

            chunks.append({
                "content": chunk_text,
                "token_count": len(chunk_words),
                "metadata": chunk_metadata,
            })

        return chunks

    async def process_document(
        self,
        document_id: UUID,
        file_content: bytes,
        content_type: str,
    ) -> dict[str, Any]:
        """Process a document: extract text, chunk, embed, and store."""
        from app.db.session import AsyncSessionLocal
        from app.models.document import DocumentStatus

        async with AsyncSessionLocal() as session:
            # Get document
            result = await session.execute(
                select(Document).where(Document.id == document_id)
            )
            document = result.scalar_one_or_none()

            if not document:
                raise ValueError(f"Document {document_id} not found")

            try:
                # Update status to processing
                document.status = DocumentStatus.PROCESSING
                document.error_message = None
                await session.commit()

                # Extract text
                text, page_count = self.extract_text(file_content, content_type)
                document.page_count = page_count
                await session.commit()

                # Chunk text
                chunks = self.chunk_text(text, {
                    "document_type": document.document_type,
                    "specialty": document.specialty,
                    "language": document.language,
                })

                # Update status to chunked
                document.status = DocumentStatus.CHUNKED
                document.chunk_count = len(chunks)
                await session.commit()

                # Add chunks with embeddings
                embedded_count = await self.vector_store.add_chunks(document_id, chunks, session)

                # Update document with final counts
                document.embedded_count = embedded_count
                document.status = DocumentStatus.COMPLETED
                from datetime import datetime, timezone
                document.completed_at = datetime.now(timezone.utc)
                await session.commit()

                return {
                    "document_id": str(document_id),
                    "status": "completed",
                    "page_count": page_count,
                    "chunk_count": len(chunks),
                    "embedded_count": embedded_count,
                }

            except Exception as e:
                document.status = DocumentStatus.FAILED
                document.error_message = str(e)
                await session.commit()
                raise


async def process_document_background(document_id: UUID, file_content: bytes, content_type: str):
    """Background task for document processing."""
    processor = DocumentProcessor()
    return await processor.process_document(document_id, file_content, content_type)