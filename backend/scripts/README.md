# Backend Scripts

## Document Ingestion

Ingest documents into the RAG system for agent knowledge retrieval.

### Prerequisites

1. Database running: `docker-compose up -d db`
2. Dependencies installed: `pip install -r requirements.txt`
3. Environment configured: `.env` with `DATABASE_URL` and AWS credentials

### Single File

```bash
python -m scripts.ingest_documents \
    --file /path/to/document.pdf \
    --user-id 123e4567-e89b-12d3-a456-426614174000 \
    --org-id 123e4567-e89b-12d3-a456-426614174001 \
    --type guideline \
    --specialty cardiology
```

### Directory (Batch)

```bash
python -m scripts.ingest_documents \
    --dir /path/to/documents \
    --user-id 123e4567-e89b-12d3-a456-426614174000 \
    --recursive \
    --extensions .pdf .docx .txt
```

### Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| `--file` | One of file/dir | Single file path |
| `--dir` | One of file/dir | Directory path |
| `--user-id` | Yes | UUID of user uploading |
| `--org-id` | No | Organization UUID |
| `--type` | No | Document type (guideline, research, patient_education, etc.) |
| `--specialty` | No | Medical specialty (cardiology, oncology, etc.) |
| `--language` | No | Language code (default: en) |
| `--recursive` | No | Recursively scan subdirectories |
| `--extensions` | No | File extensions to include |

## Running with Docker

```bash
# Start all services
docker-compose -f docker-compose.yml -f docker-compose.override.yml up -d

# Run ingestion inside backend container
docker-compose exec backend python -m scripts.ingest_documents --file /app/uploads/doc.pdf --user-id <uuid>
```