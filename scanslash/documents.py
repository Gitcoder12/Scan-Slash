"""Bounded text extraction for common academic document formats.

Symlinked corpus files are excluded so recursive scans stay inside the
user-selected directory tree. OCR is intentionally not performed.
"""
from __future__ import annotations

import os
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

SUPPORTED_EXTENSIONS = {".txt", ".md", ".markdown", ".tex", ".pdf", ".docx"}

MAX_INPUT_BYTES = 20 * 1024 * 1024
MAX_EXTRACTED_CHARS = 1_500_000
MAX_PDF_PAGES = 500
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_DOCX_MEMBERS = 2_000


class DocumentReadError(ValueError):
    """Raised when a document cannot be safely converted to text for review."""


def _check_extracted_size(text: str, file_path: Path) -> str:
    if len(text) > MAX_EXTRACTED_CHARS:
        raise DocumentReadError(
            f"Extracted text from '{file_path.name}' exceeds the "
            f"{MAX_EXTRACTED_CHARS:,}-character processing limit."
        )
    if not text.strip():
        raise DocumentReadError(f"No readable text found in '{file_path}'.")
    return text


def extract_text(path: str | Path) -> str:
    file_path = Path(path)
    suffix = file_path.suffix.lower()

    if file_path.is_symlink():
        raise DocumentReadError(f"Refusing to read symlinked document: {file_path}")
    if file_path.is_dir():
        raise DocumentReadError(
            f"Input path is a directory, not a file: {file_path}. "
            "Pass a single paper file to review."
        )
    if not file_path.is_file():
        raise DocumentReadError(f"Input file does not exist: {file_path}")
    if suffix not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentReadError(
            f"Unsupported file type '{suffix or '[no extension]'}'. Supported: {supported}"
        )

    try:
        file_size = file_path.stat().st_size
        if file_size > MAX_INPUT_BYTES:
            raise DocumentReadError(
                f"Input '{file_path.name}' exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MB "
                "file-size limit."
            )

        if suffix in {".txt", ".md", ".markdown", ".tex"}:
            try:
                text = file_path.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError as exc:
                raise DocumentReadError(
                    f"Could not decode '{file_path.name}' as UTF-8 text. "
                    "Save the file using UTF-8 encoding and try again."
                ) from exc
            return _check_extracted_size(text, file_path)

        if suffix == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError as exc:
                raise DocumentReadError(
                    "PDF support requires pypdf. Install dependencies with: "
                    "python -m pip install -r requirements.txt"
                ) from exc

            reader = PdfReader(str(file_path))
            if reader.is_encrypted:
                raise DocumentReadError(
                    f"PDF '{file_path.name}' is encrypted/password-protected and cannot be read."
                )
            if len(reader.pages) > MAX_PDF_PAGES:
                raise DocumentReadError(
                    f"PDF '{file_path.name}' has {len(reader.pages)} pages; "
                    f"the limit is {MAX_PDF_PAGES}."
                )

            pdf_chunks: list[str] = []
            extracted_chars = 0
            for page in reader.pages:
                page_text = page.extract_text() or ""
                extracted_chars += len(page_text)
                if extracted_chars > MAX_EXTRACTED_CHARS:
                    raise DocumentReadError(
                        f"Extracted PDF text exceeds the {MAX_EXTRACTED_CHARS:,}-character "
                        "processing limit."
                    )
                if page_text:
                    pdf_chunks.append(page_text)
            pdf_text = "\n\n".join(pdf_chunks)
            if not pdf_text.strip():
                raise DocumentReadError(
                    f"No selectable text found in PDF '{file_path.name}'. "
                    "Image-only or scanned PDFs require OCR before running ScanSlash."
                )
            return _check_extracted_size(pdf_text, file_path)

        # Validate the compressed archive before python-docx expands XML parts.
        try:
            with ZipFile(file_path) as archive:
                members = archive.infolist()
                if len(members) > MAX_DOCX_MEMBERS:
                    raise DocumentReadError(
                        f"DOCX '{file_path.name}' contains too many archive entries."
                    )
                uncompressed_size = sum(member.file_size for member in members)
                if uncompressed_size > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise DocumentReadError(
                        f"DOCX '{file_path.name}' expands beyond the "
                        f"{MAX_DOCX_UNCOMPRESSED_BYTES // (1024 * 1024)} MB processing limit."
                    )
                if any(
                    member.flag_bits & 0x1
                    or PurePosixPath(member.filename.replace("\\", "/")).is_absolute()
                    or ".." in PurePosixPath(member.filename.replace("\\", "/")).parts
                    for member in members
                ):
                    raise DocumentReadError(
                        f"DOCX '{file_path.name}' contains unsupported archive entries."
                    )
                names = {member.filename for member in members}
                if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                    raise DocumentReadError(
                        f"'{file_path.name}' is not a valid DOCX document."
                    )
        except BadZipFile as exc:
            raise DocumentReadError(
                f"'{file_path.name}' is not a valid DOCX archive."
            ) from exc

        try:
            from docx import Document
        except ImportError as exc:
            raise DocumentReadError(
                "DOCX support requires python-docx. Install dependencies with: "
                "python -m pip install -r requirements.txt"
            ) from exc

        document = Document(str(file_path))
        docx_chunks: list[str] = []
        extracted_chars = 0
        for paragraph in document.paragraphs:
            value = paragraph.text
            if value.strip():
                extracted_chars += len(value)
                if extracted_chars > MAX_EXTRACTED_CHARS:
                    raise DocumentReadError(
                        f"Extracted DOCX text exceeds the {MAX_EXTRACTED_CHARS:,}-character "
                        "processing limit."
                    )
                docx_chunks.append(value)

        for table in document.tables:
            for row in table.rows:
                seen_cells: set[int] = set()
                cell_texts: list[str] = []
                for cell in row.cells:
                    cell_id = id(cell._tc)
                    if cell_id in seen_cells:
                        continue
                    seen_cells.add(cell_id)
                    stripped = cell.text.strip()
                    if stripped:
                        cell_texts.append(stripped)
                if not cell_texts:
                    continue
                value = " | ".join(cell_texts)
                extracted_chars += len(value)
                if extracted_chars > MAX_EXTRACTED_CHARS:
                    raise DocumentReadError(
                        f"Extracted DOCX text exceeds the {MAX_EXTRACTED_CHARS:,}-character "
                        "processing limit."
                    )
                docx_chunks.append(value)

        return _check_extracted_size("\n".join(docx_chunks), file_path)

    except DocumentReadError:
        raise
    except Exception as exc:
        raise DocumentReadError(f"Could not read '{file_path}': {exc}") from exc


def discover_documents(
    paths: list[str | Path],
    exclude: str | Path | None = None,
) -> list[Path]:
    """Expand user-selected paths without following symlinked corpus entries."""
    excluded = Path(exclude).resolve() if exclude else None
    found: dict[str, Path] = {}

    for item in paths:
        root = Path(item)
        if root.is_symlink():
            continue

        if root.is_file():
            candidates = [root]
            root_directory = root.parent.resolve()
        elif root.is_dir():
            root_directory = root.resolve()
            candidates = []
            for directory, directory_names, file_names in os.walk(
                root, followlinks=False
            ):
                current = Path(directory)
                directory_names[:] = [
                    name for name in directory_names
                    if not (current / name).is_symlink()
                ]
                for name in file_names:
                    candidate = current / name
                    if not candidate.is_symlink():
                        candidates.append(candidate)
        else:
            continue

        for candidate in candidates:
            if candidate.is_symlink():
                continue
            if candidate.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            resolved = candidate.resolve()
            if excluded and resolved == excluded:
                continue
            try:
                resolved.relative_to(root_directory)
            except ValueError:
                continue
            found[str(resolved)] = candidate

    return sorted(found.values(), key=lambda path: str(path).casefold())
