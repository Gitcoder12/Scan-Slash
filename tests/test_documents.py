import tempfile
import unittest
from pathlib import Path

from scanslash.documents import DocumentReadError, discover_documents, extract_text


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
