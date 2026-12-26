from io import BytesIO
from pathlib import Path
from pypdf import PdfReader
from docx import Document as DocxDocument
from app.config import settings


def extract_text(filename: str, raw: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(BytesIO(raw))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif suffix == ".docx":
        doc = DocxDocument(BytesIO(raw))
        text = "\n".join(p.text for p in doc.paragraphs)
    elif suffix == ".txt":
        text = raw.decode("utf-8-sig", errors="replace")
    else:
        raise ValueError("Unsupported file type. Upload PDF, DOCX or TXT.")
    cleaned = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    if not cleaned:
        raise ValueError("No extractable text found in the document.")
    return cleaned


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    size = size or settings.chunk_size
    overlap = settings.chunk_overlap if overlap is None else overlap
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Require size > overlap >= 0.")
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap
    return chunks
