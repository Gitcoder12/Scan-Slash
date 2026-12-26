"""CLI input/corpus boundary and end-to-end tests."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scanslash import cli
from scanslash.cli import main, unique_source_label


class SourceLabelTests(unittest.TestCase):
    def test_duplicate_basenames_keep_distinct_source_labels(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = root / "group-a" / "paper.txt"
            second = root / "group-b" / "paper.txt"
            third = root / "another-root" / "group-a" / "paper.txt"
            existing: dict[str, str] = {}

            first_label = unique_source_label(first, existing)
            existing[first_label] = "first"
            second_label = unique_source_label(second, existing)
            existing[second_label] = "second"
            third_label = unique_source_label(third, existing)

        self.assertEqual(first_label, "paper.txt")
        self.assertEqual(second_label, "group-b/paper.txt")
        self.assertEqual(third_label, "group-a/paper.txt")

    def test_repeated_parent_and_basename_get_numeric_disambiguator(self):
        existing = {"paper.txt": "first", "group-a/paper.txt": "second"}

        label = unique_source_label(
            Path("/different-root/group-a/paper.txt"),
            existing,
        )

        self.assertEqual(label, "group-a/paper.txt (2)")


class CliEndToEndTests(unittest.TestCase):
    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exit_code = main(argv)
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_end_to_end_review_writes_json_and_html_reports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paper = root / "paper.txt"
            corpus_dir = root / "corpus"
            corpus_dir.mkdir()
            source = corpus_dir / "reference.txt"
            json_out = root / "reports" / "review.json"
            html_out = root / "reports" / "review.html"

            shared = (
                "Researchers evaluate models with carefully designed experiments "
                "and transparent reporting methods"
            )
            paper.write_text(
                f"Introductory paragraph. {shared}. Closing remarks (Smith & Jones, 2024).\n\n"
                "## References\nSmith & Jones (2024).",
                encoding="utf-8",
            )
            source.write_text(f"{shared}. Background discussion.", encoding="utf-8")

            exit_code, stdout, stderr = self._run_cli(
                [
                    str(paper),
                    "--corpus",
                    str(corpus_dir),
                    "--json-out",
                    str(json_out),
                    "--html-out",
                    str(html_out),
                ]
            )

            self.assertEqual(exit_code, 0, msg=stderr)
            self.assertEqual(stderr, "")
            self.assertIn("ScanSlash review: paper.txt", stdout)
            self.assertTrue(json_out.is_file())
            self.assertTrue(html_out.is_file())

            payload = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(payload["document_name"], "paper.txt")
            self.assertEqual(payload["sources_checked"], 1)
            self.assertGreater(payload["exact_matched_words"], 0)
            self.assertTrue(payload["citation_review"]["references_heading_found"])

            html = html_out.read_text(encoding="utf-8")
            self.assertIn("ScanSlash Academic Similarity Review", html)
            self.assertIn("reference.txt", html)

    def test_rejects_missing_corpus_path_explicitly(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paper = root / "paper.txt"
            paper.write_text("Research draft text for testing.", encoding="utf-8")
            missing = root / "does-not-exist"

            exit_code, _, stderr = self._run_cli([str(paper), "--corpus", str(missing)])

            self.assertEqual(exit_code, 2)
            self.assertIn("Corpus path does not exist", stderr)

    def test_rejects_unsupported_explicit_corpus_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paper = root / "paper.txt"
            paper.write_text("Research draft text for testing.", encoding="utf-8")
            csv_file = root / "table.csv"
            csv_file.write_text("a,b\n1,2\n", encoding="utf-8")

            exit_code, _, stderr = self._run_cli([str(paper), "--corpus", str(csv_file)])

            self.assertEqual(exit_code, 2)
            self.assertIn("Unsupported corpus file type", stderr)

    def test_empty_corpus_directory_gives_actionable_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paper = root / "paper.txt"
            paper.write_text("Research draft text for testing.", encoding="utf-8")
            empty_dir = root / "corpus"
            empty_dir.mkdir()

            exit_code, _, stderr = self._run_cli([str(paper), "--corpus", str(empty_dir)])

            self.assertEqual(exit_code, 2)
            self.assertIn("No supported reference files", stderr)

    def test_rejects_min_phrase_words_below_three_before_reading_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            exit_code, _, stderr = self._run_cli(
                [
                    str(root / "missing.txt"),
                    "--corpus",
                    str(root / "missing-corpus"),
                    "--min-phrase-words",
                    "2",
                ]
            )
            self.assertEqual(exit_code, 2)
            self.assertIn("at least 3", stderr)

    def test_refuses_to_overwrite_input_paper_or_write_to_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paper = root / "paper.txt"
            corpus = root / "source.txt"
            out_dir = root / "reports"
            out_dir.mkdir()
            paper.write_text("Paper content with several words.", encoding="utf-8")
            corpus.write_text("Source content with several words.", encoding="utf-8")

            exit_code, _, stderr = self._run_cli(
                [str(paper), "--corpus", str(corpus), "--json-out", str(paper)]
            )
            self.assertEqual(exit_code, 2)
            self.assertIn("Refusing to overwrite", stderr)

            exit_code, _, stderr = self._run_cli(
                [str(paper), "--corpus", str(corpus), "--html-out", str(out_dir)]
            )
            self.assertEqual(exit_code, 2)
            self.assertIn("is a directory", stderr)

    def test_rejects_corpus_over_file_and_byte_limits(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            paper = root / "paper.txt"
            corpus = root / "corpus"
            corpus.mkdir()
            paper.write_text("Paper text here.", encoding="utf-8")
            (corpus / "a.txt").write_text("Source alpha text.", encoding="utf-8")
            (corpus / "b.txt").write_text("Source beta text.", encoding="utf-8")

            with patch.object(cli, "MAX_CORPUS_FILES", 1):
                exit_code, _, stderr = self._run_cli([str(paper), "--corpus", str(corpus)])
            self.assertEqual(exit_code, 2)
            self.assertIn("limit is 1", stderr)

            with patch.object(cli, "MAX_CORPUS_TOTAL_BYTES", 10):
                exit_code, _, stderr = self._run_cli([str(paper), "--corpus", str(corpus)])
            self.assertEqual(exit_code, 2)
            self.assertIn("total processing limit", stderr)


if __name__ == "__main__":
    unittest.main()
