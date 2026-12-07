#!/usr/bin/env python
"""RAG Document Ingestion Script.

Usage:
    python -m scripts.ingest_documents --file /path/to/document.pdf --user-id <uuid> [--org-id <uuid>] [--type guideline] [--specialty cardiology]
    python -m scripts.ingest_documents --dir /path/to/documents --user-id <uuid> [--recursive]
"""

import argparse
import asyncio
import mimetypes
import os
import sys
from pathlib import Path
from uuid import UUID, uuid4

# Add backend to path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import AsyncSessionLocal
from app.models.document import Document, DocumentStatus
from app.models.user import User
from app.services.document_processor import DocumentProcessor
from app.services.embedding import get_embedding_service


async def ingest_file(
    file_path: Path,
    user_id: UUID,
    organization_id: UUID | None = None,
    document_type: str | None = None,
    specialty: str | None = None,
    language: str = "en",
) -> dict:
    """Ingest a single file into the RAG system."""
    # Read file
    file_content = file_path.read_bytes()
    file_size = len(file_content)
    content_type, _ = mimetypes.guess_type(str(file_path))
    content_type = content_type or "application/octet-stream"

    # Determine filename
    filename = file_path.name

    print(f"Ingesting: {filename} ({file_size} bytes, {content_type})")

    # Create document record
    async with AsyncSessionLocal() as session:
        # Verify user exists
        user = await session.get(User, user_id)
        if not user:
            raise ValueError(f"User {user_id} not found")

        document = Document(
            id=uuid4(),
            uploaded_by_user_id=user_id,
            organization_id=organization_id,
            filename=f"{uuid4()}_{filename}",
            original_filename=filename,
            content_type=content_type,
            file_size=file_size,
            storage_path=f"uploads/{user_id}/{filename}",
            status=DocumentStatus.UPLOADED,
            document_type=document_type,
            specialty=specialty,
            language=language,
        )

        session.add(document)
        await session.commit()
        await session.refresh(document)

        document_id = document.id

    # Process document
    processor = DocumentProcessor()

    try:
        result = await processor.process_document(
            document_id=document_id,
            file_content=file_content,
            content_type=content_type,
        )
        print(f"  ✓ Completed: {result['chunk_count']} chunks, {result['embedded_count']} embedded")
        return result
    except Exception as e:
        print(f"  ✗ Failed: {e}")
        raise


async def ingest_directory(
    dir_path: Path,
    user_id: UUID,
    organization_id: UUID | None = None,
    document_type: str | None = None,
    specialty: str | None = None,
    language: str = "en",
    recursive: bool = False,
    extensions: list[str] | None = None,
) -> list[dict]:
    """Ingest all supported files in a directory."""
    if extensions is None:
        extensions = [".pdf", ".docx", ".doc", ".txt", ".md"]

    pattern = "**/*" if recursive else "*"
    files = [
        f for f in dir_path.glob(pattern)
        if f.is_file() and f.suffix.lower() in extensions
    ]

    print(f"Found {len(files)} files to ingest")

    results = []
    for file_path in files:
        try:
            result = await ingest_file(
                file_path=file_path,
                user_id=user_id,
                organization_id=organization_id,
                document_type=document_type,
                specialty=specialty,
                language=language,
            )
            results.append({"file": str(file_path), "status": "success", **result})
        except Exception as e:
            results.append({"file": str(file_path), "status": "failed", "error": str(e)})

    return results


async def main():
    parser = argparse.ArgumentParser(description="Ingest documents into Healthcare AI RAG system")
    parser.add_argument("--file", type=Path, help="Single file to ingest")
    parser.add_argument("--dir", type=Path, help="Directory of files to ingest")
    parser.add_argument("--user-id", type=UUID, required=True, help="User ID (UUID)")
    parser.add_argument("--org-id", type=UUID, help="Organization ID (UUID)")
    parser.add_argument("--type", dest="document_type", help="Document type (e.g., guideline, research, patient_education)")
    parser.add_argument("--specialty", help="Medical specialty (e.g., cardiology, oncology)")
    parser.add_argument("--language", default="en", help="Document language code")
    parser.add_argument("--recursive", action="store_true", help="Recursively scan directories")
    parser.add_argument("--extensions", nargs="+", help="File extensions to include")

    args = parser.parse_args()

    if not args.file and not args.dir:
        parser.error("Either --file or --dir is required")

    if args.file:
        if not args.file.exists():
            print(f"Error: File not found: {args.file}")
            sys.exit(1)

        await ingest_file(
            file_path=args.file,
            user_id=args.user_id,
            organization_id=args.org_id,
            document_type=args.document_type,
            specialty=args.specialty,
            language=args.language,
        )
    elif args.dir:
        if not args.dir.exists() or not args.dir.is_dir():
            print(f"Error: Directory not found: {args.dir}")
            sys.exit(1)

        await ingest_directory(
            dir_path=args.dir,
            user_id=args.user_id,
            organization_id=args.org_id,
            document_type=args.document_type,
            specialty=args.specialty,
            language=args.language,
            recursive=args.recursive,
            extensions=args.extensions,
        )

    print("\n✓ Ingestion complete!")


if __name__ == "__main__":
    asyncio.run(main())