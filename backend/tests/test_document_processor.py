
import io

import pytest
from docx import Document as DocxDocument

from app.services.document_processor import DocumentProcessor


@pytest.fixture
def processor():
    # Avoid initializing Bedrock/Ollama and the vector store.
    instance = DocumentProcessor.__new__(DocumentProcessor)
    instance.chunk_size = 1000
    instance.chunk_overlap = 200
    return instance


def test_extract_text_from_txt(processor):
    content = b"Synthetic patient clinical information."

    text, page_count = processor.extract_text(
        content,
        "text/plain",
    )

    assert text == "Synthetic patient clinical information."
    assert page_count == 1


def test_extract_text_rejects_unsupported_type(processor):
    with pytest.raises(ValueError, match="Unsupported content type"):
        processor.extract_text(
            b"synthetic content",
            "application/octet-stream",
        )


def test_extract_text_from_docx(processor):
    document = DocxDocument()

    document.add_paragraph("Synthetic clinical report")

    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Patient"
    table.cell(0, 1).text = "Test Patient"

    buffer = io.BytesIO()
    document.save(buffer)

    text, page_count = processor.extract_text_from_docx(
        buffer.getvalue()
    )

    assert "Synthetic clinical report" in text
    assert "Patient | Test Patient" in text
    assert page_count >= 1


def test_extract_text_from_pdf(processor, monkeypatch):
    from app.services import document_processor

    class FakePage:
        def __init__(self, content):
            self.content = content

        def extract_text(self):
            return self.content

    class FakePdfReader:
        def __init__(self, file_object):
            self.pages = [
                FakePage("Synthetic PDF page one"),
                FakePage("Synthetic PDF page two"),
            ]

    monkeypatch.setattr(
        document_processor.pypdf,
        "PdfReader",
        FakePdfReader,
    )

    text, page_count = processor.extract_text_from_pdf(
        b"synthetic pdf bytes"
    )

    assert "Synthetic PDF page one" in text
    assert "Synthetic PDF page two" in text
    assert page_count == 2


def test_chunk_text_returns_empty_for_empty_input(processor):
    chunks = processor.chunk_text("")

    assert chunks == []


def test_chunk_text_skips_short_content(processor):
    chunks = processor.chunk_text(
        "This text is shorter than fifty characters."
    )

    assert chunks == []


def test_chunk_text_creates_single_chunk(processor):
    content = " ".join(["clinical"] * 100)

    chunks = processor.chunk_text(content)

    assert len(chunks) == 1
    assert chunks[0]["token_count"] == 100
    assert chunks[0]["metadata"]["chunk_index"] == 0


def test_chunk_text_creates_overlapping_chunks(processor):
    words = [f"word{i}" for i in range(1800)]
    content = " ".join(words)

    chunks = processor.chunk_text(content)

    assert len(chunks) == 2

    assert chunks[0]["token_count"] == 1000
    assert chunks[1]["token_count"] == 1000

    first_words = chunks[0]["content"].split()
    second_words = chunks[1]["content"].split()

    assert first_words[800:] == second_words[:200]


def test_chunk_text_preserves_metadata(processor):
    content = " ".join(["medical"] * 100)

    chunks = processor.chunk_text(
        content,
        metadata={
            "document_type": "clinical_report",
            "specialty": "cardiology",
            "language": "en",
        },
    )

    metadata = chunks[0]["metadata"]

    assert metadata["document_type"] == "clinical_report"
    assert metadata["specialty"] == "cardiology"
    assert metadata["language"] == "en"


def test_chunk_text_records_word_positions(processor):
    content = " ".join([f"word{i}" for i in range(100)])

    chunks = processor.chunk_text(content)

    assert chunks[0]["metadata"]["start_word"] == 0
    assert chunks[0]["metadata"]["end_word"] == 100
