import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZipFile

from scanslash.documents import DocumentReadError, discover_documents, extract_text
import scanslash.documents as documents


class DocumentLoaderTests(unittest.TestCase):
    def test_reads_utf8_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.txt"
            path.write_text("Research paper content.", encoding="utf-8")
            self.assertEqual(extract_text(path), "Research paper content.")

    def test_unsupported_extension_has_helpful_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.xyz"
            path.write_text("content", encoding="utf-8")
            with self.assertRaisesRegex(DocumentReadError, "Unsupported file type"):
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


    def test_rejects_oversized_input_before_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.txt"
            path.write_text("x" * 32, encoding="utf-8")
            with patch.object(documents, "MAX_INPUT_BYTES", 16):
                with self.assertRaisesRegex(DocumentReadError, "file-size limit"):
                    extract_text(path)

    def test_rejects_extracted_text_over_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "paper.txt"
            path.write_text("x" * 32, encoding="utf-8")
            with patch.object(documents, "MAX_EXTRACTED_CHARS", 16):
                with self.assertRaisesRegex(DocumentReadError, "processing limit"):
                    extract_text(path)

    def test_rejects_docx_archive_expansion_before_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bomb.docx"
            buffer = io.BytesIO()
            with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
                archive.writestr("[Content_Types].xml", "<Types/>")
                archive.writestr("word/document.xml", "x" * 2048)
            path.write_bytes(buffer.getvalue())

            with patch.object(documents, "MAX_DOCX_UNCOMPRESSED_BYTES", 1024):
                with self.assertRaisesRegex(DocumentReadError, "expands beyond"):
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
