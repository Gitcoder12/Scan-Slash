"""Text extraction for common academic document formats.

PDF extraction reads embedded/selectable text only. Image-only scans need OCR,
which is intentionally not performed automatically.
"""
from __future__ import annotations

from pathlib import Path

SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".tex", ".pdf", ".docx"}


class DocumentReadError(ValueError):
    """Raised when a document cannot be converted to text for review."""


def extract_text(path: str | Path) -> str:
    file_path = Path(path)
    suffix = file_path.suffix.lower()

    if not file_path.is_file():
        raise DocumentReadError(f"Input file does not exist: {file_path}")
    if suffix not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentReadError(
            f"Unsupported file type '{suffix or '[no extension]'}'. Supported: {supported}"
        )

    try:
        if suffix in {".txt", ".md", ".markdown", ".tex"}:
            text = file_path.read_text(encoding="utf-8-sig")
        elif suffix == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError as exc:
                raise DocumentReadError(
                    "PDF support requires pypdf. Install dependencies with: "
                    "python -m pip install -r requirements.txt"
                ) from exc
            reader = PdfReader(str(file_path))
            text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
            if not text.strip():
                raise DocumentReadError(
                    "No selectable text was found in this PDF. It may be image-only; "
                    "OCR is not included in this release."
                )
        else:  # .docx
            try:
                from docx import Document
            except ImportError as exc:
                raise DocumentReadError(
                    "DOCX support requires python-docx. Install dependencies with: "
                    "python -m pip install -r requirements.txt"
                ) from exc
            document = Document(str(file_path))
            chunks = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
            for table in document.tables:
                for row in table.rows:
                    chunks.append(" | ".join(cell.text.strip() for cell in row.cells))
            text = "\n".join(chunks)
    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(f"Could not read '{file_path}': {exc}") from exc

    if not text.strip():
        raise DocumentReadError(f"No readable text found in '{file_path}'.")
    return text


def discover_documents(paths: list[str | Path], exclude: str | Path | None = None) -> list[Path]:
    """Expand files/directories recursively, de-duplicate and return stable ordering."""
    excluded = Path(exclude).resolve() if exclude else None
    found: dict[str, Path] = {}
    for item in paths:
        path = Path(item)
        if path.is_file():
            candidates = [path]
        elif path.is_dir():
            candidates = sorted(p for p in path.rglob("*") if p.is_file())
        else:
            continue

        for candidate in candidates:
            if candidate.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            resolved = candidate.resolve()
            if excluded and resolved == excluded:
                continue
            found[str(resolved)] = candidate
    return sorted(found.values(), key=lambda p: str(p).casefold())
