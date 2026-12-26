import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from scanslash import documents
from scanslash.documents import DocumentReadError, discover_documents, extract_text


def _minimal_pdf_with_text(text: str) -> bytes:
    """Create a minimal valid single-page PDF containing selectable ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET\n".encode("ascii")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        ),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"endstream endobj\n"
        ),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(out)


class DocumentLoaderTests(unittest.TestCase):
    def test_reads_utf8_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.txt"
            path.write_text("Research paper content.", encoding="utf-8")
            self.assertEqual(extract_text(path), "Research paper content.")

    def test_non_utf8_text_gives_actionable_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "latin1.txt"
            path.write_bytes(b"Smart quote \x93hello\x94")
            with self.assertRaisesRegex(DocumentReadError, "UTF-8"):
                extract_text(path)

    def test_directory_passed_as_input_gives_clear_error(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            self.assertRaisesRegex(DocumentReadError, "is a directory"),
        ):
            extract_text(tmp)

    def test_unsupported_extension_has_helpful_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.xyz"
            path.write_text("content", encoding="utf-8")
            with self.assertRaisesRegex(DocumentReadError, "Unsupported file type"):
                extract_text(path)

    def test_reads_selectable_pdf_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.pdf"
            path.write_bytes(_minimal_pdf_with_text("Selectable academic PDF text"))
            self.assertIn("Selectable academic PDF text", extract_text(path))

    def test_blank_or_scanned_pdf_mentions_ocr(self):
        from pypdf import PdfWriter

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scanned.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=200, height=200)
            with path.open("wb") as handle:
                writer.write(handle)

            with self.assertRaisesRegex(DocumentReadError, "OCR"):
                extract_text(path)

    def test_rejects_encrypted_pdf(self):
        from pypdf import PdfWriter

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "locked.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=200, height=200)
            writer.encrypt("secret")
            with path.open("wb") as handle:
                writer.write(handle)

            with self.assertRaisesRegex(DocumentReadError, "encrypted"):
                extract_text(path)

    def test_rejects_pdf_over_page_limit(self):
        from pypdf import PdfWriter

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "long.pdf"
            writer = PdfWriter()
            for _ in range(3):
                writer.add_blank_page(width=200, height=200)
            with path.open("wb") as handle:
                writer.write(handle)

            with (
                patch.object(documents, "MAX_PDF_PAGES", 2),
                self.assertRaisesRegex(DocumentReadError, "limit is 2"),
            ):
                extract_text(path)

    def test_reads_docx_paragraphs_and_table_text(self):
        from docx import Document

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.docx"
            document = Document()
            document.add_paragraph("Research text in a paragraph.")
            table = document.add_table(rows=1, cols=2)
            table.cell(0, 0).text = "Table left"
            table.cell(0, 1).text = "Table right"
            document.save(path)

            extracted = extract_text(path)
            self.assertIn("Research text in a paragraph.", extracted)
            self.assertIn("Table left", extracted)
            self.assertIn("Table right", extracted)

    def test_docx_skips_empty_table_rows_and_deduplicates_merged_cells(self):
        from docx import Document

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "merged.docx"
            document = Document()
            table = document.add_table(rows=2, cols=3)
            merged = table.cell(0, 0).merge(table.cell(0, 2))
            merged.text = "Merged header"
            document.save(path)

            extracted = extract_text(path)
            self.assertEqual(extracted, "Merged header")

    def test_docx_with_only_empty_table_reports_no_readable_text(self):
        from docx import Document

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty_table.docx"
            document = Document()
            document.add_table(rows=2, cols=2)
            document.save(path)

            with self.assertRaisesRegex(DocumentReadError, "No readable text"):
                extract_text(path)

    def test_rejects_oversized_input_before_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.txt"
            path.write_text("x" * 32, encoding="utf-8")
            with (
                patch.object(documents, "MAX_INPUT_BYTES", 16),
                self.assertRaisesRegex(DocumentReadError, "file-size limit"),
            ):
                extract_text(path)

    def test_rejects_extracted_text_over_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.txt"
            path.write_text("x" * 32, encoding="utf-8")
            with (
                patch.object(documents, "MAX_EXTRACTED_CHARS", 16),
                self.assertRaisesRegex(DocumentReadError, "processing limit"),
            ):
                extract_text(path)

    def test_rejects_docx_archive_expansion_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bomb.docx"
            buffer = io.BytesIO()
            with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr("[Content_Types].xml", "<Types/>")
                archive.writestr("word/document.xml", "x" * 2048)
            path.write_bytes(buffer.getvalue())

            with (
                patch.object(documents, "MAX_DOCX_UNCOMPRESSED_BYTES", 1024),
                self.assertRaisesRegex(DocumentReadError, "expands beyond"),
            ):
                extract_text(path)

    def test_rejects_docx_archive_with_backslash_or_absolute_traversal(self):
        for bad_entry in (r"..\evil.xml", "/etc/passwd"):
            with self.subTest(bad_entry=bad_entry), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "traversal.docx"
                buffer = io.BytesIO()
                with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
                    archive.writestr("[Content_Types].xml", "<Types/>")
                    archive.writestr("word/document.xml", "<w:document/>")
                    archive.writestr(bad_entry, "bad")
                path.write_bytes(buffer.getvalue())

                with self.assertRaisesRegex(DocumentReadError, "unsupported archive entries"):
                    extract_text(path)

    def test_rejects_symlinked_input_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root.parent / f"{root.name}-outside.txt"
            outside.write_text("private material", encoding="utf-8")
            link = root / "source.txt"
            try:
                link.symlink_to(outside)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"symlinks unavailable: {exc}")

            with self.assertRaisesRegex(DocumentReadError, "symlinked"):
                extract_text(link)

    def test_recursive_discovery_does_not_follow_symlinked_files_or_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "normal.txt").write_text("normal", encoding="utf-8")
            outside = root.parent / f"{root.name}-outside"
            outside.mkdir()
            (outside / "secret.txt").write_text("secret", encoding="utf-8")
            (root / "linked-file.txt").symlink_to(outside / "secret.txt")
            (root / "linked-dir").symlink_to(outside, target_is_directory=True)

            found = discover_documents([root])
            self.assertEqual([path.name for path in found], ["normal.txt"])

    def test_discovers_supported_files_recursively(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "paper.txt").write_text("one", encoding="utf-8")
            (root / "nested").mkdir()
            (root / "nested" / "source.md").write_text("two", encoding="utf-8")
            (root / "ignore.csv").write_text("three", encoding="utf-8")
            results = discover_documents([root])
            self.assertEqual({p.suffix for p in results}, {".txt", ".md"})
            self.assertEqual(len(results), 2)


if __name__ == "__main__":
    unittest.main()
