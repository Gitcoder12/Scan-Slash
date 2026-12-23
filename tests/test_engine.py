import unittest
from unittest.mock import patch

import scanslash.engine as engine
from scanslash.engine import citation_review, integrity_review, review_document


class SimilarityEngineTests(unittest.TestCase):
    def setUp(self):
        self.paper = (
            "This paper investigates reliable machine learning systems in modern "
            "healthcare environments. Researchers evaluate models with carefully "
            "designed experiments and transparent reporting methods. "
            "The results support future research and responsible deployment."
        )
        self.source = (
            "Researchers evaluate models with carefully designed experiments and "
            "transparent reporting methods. This source discusses a different topic."
        )

    def test_exact_phrase_is_reported_with_source_positions(self):
        report = review_document("paper.txt", self.paper, {"source.txt": self.source}, 8)
        self.assertGreater(report.exact_matched_words, 0)
        self.assertEqual(report.matches[0].match_type, "exact_phrase")
        self.assertGreaterEqual(report.matches[0].matched_words, 8)
        self.assertEqual(report.matches[0].source_id, "source.txt")

    def test_unrelated_document_has_zero_exact_coverage(self):
        report = review_document(
            "paper.txt",
            "Astronomy explores planets stars galaxies and distant cosmic objects.",
            {"source.txt": "Cooking requires ingredients recipes heat and careful timing."},
            8,
        )
        self.assertEqual(report.local_match_rate_percent, 0.0)
        self.assertEqual(report.matches, [])

    def test_aggregate_coverage_does_not_double_count_overlapping_sources(self):
        phrase = "careful research requires clear methods transparent evidence and reproducible results"
        report = review_document(
            "paper.txt",
            f"{phrase}. Additional original words explain the experimental setup and limitations.",
            {"a.txt": phrase, "b.txt": phrase},
            8,
        )
        self.assertEqual(report.exact_matched_words, len(phrase.split()))
        self.assertLessEqual(report.local_match_rate_percent, 100.0)

    def test_empty_source_collection_is_explicit(self):
        report = review_document("paper.txt", self.paper, {})
        self.assertEqual(report.sources_checked, 0)
        self.assertEqual(report.local_match_rate_percent, 0.0)
        self.assertTrue(any("No reference sources" in item for item in report.notices))

    def test_rejects_too_short_phrase_threshold(self):
        with self.assertRaises(ValueError):
            review_document("paper.txt", self.paper, {}, minimum_phrase_words=2)

    def test_citation_presence_review(self):
        result = citation_review(
            "Prior work supports this claim (Sharma et al., 2024).\\n\\nReferences\\nSharma..."
        )
        self.assertEqual(result["author_year_markers"], 1)
        self.assertTrue(result["references_heading_found"])

    def test_invisible_character_detection(self):
        flags = integrity_review("normal text\\u200b with zero width character")
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0]["codepoint"], "U+200B")

    def test_html_report_escapes_untrusted_document_content(self):
        report = review_document(
            "paper <draft>.txt",
            "A long phrase from source should be matched exactly and displayed safely.",
            {"source<&>.txt": "A long phrase from source should be matched exactly and displayed safely."},
            8,
        )
        from scanslash.engine import render_html
        html = render_html(report)
        self.assertIn("&lt;draft&gt;", html)
        self.assertNotIn("<draft>", html)

    def test_repetitive_reference_is_stopped_at_alignment_budget(self):
        repeated = "echo " * 700
        with self.assertRaisesRegex(ValueError, "alignment budget"):
            review_document(
                "paper.txt",
                repeated,
                {"repetitive.txt": repeated},
                minimum_phrase_words=3,
            )

    def test_rejects_documents_over_token_budget(self):
        with patch.object(engine, "MAX_TOKENS_PER_DOCUMENT", 10):
            with self.assertRaisesRegex(ValueError, "Submission exceeds"):
                review_document(
                    "paper.txt",
                    "one two three four five six seven eight nine ten eleven",
                    {"source.txt": "short reference source text"},
                )

    def test_rejects_too_many_reference_sources(self):
        with patch.object(engine, "MAX_REFERENCE_SOURCES", 1):
            with self.assertRaisesRegex(ValueError, "source limit"):
                review_document(
                    "paper.txt",
                    self.paper,
                    {"one.txt": self.source, "two.txt": self.source},
                )

    def test_minimum_phrase_length_must_be_an_integer(self):
        for value in (3.5, True, "8"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "integer"):
                    review_document("paper.txt", self.paper, {}, value)

    def test_reference_source_text_must_be_a_string(self):
        with self.assertRaisesRegex(ValueError, "must contain text"):
            review_document("paper.txt", self.paper, {"source.txt": None})


if __name__ == "__main__":
    unittest.main()
