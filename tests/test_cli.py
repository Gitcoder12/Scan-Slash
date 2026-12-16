"""CLI input/corpus boundary tests."""

import tempfile
import unittest
from pathlib import Path

from scanslash.cli import unique_source_label


class SourceLabelTests(unittest.TestCase):
    def test_duplicate_basenames_keep_distinct_source_labels(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first = root / "group-a" / "paper.txt"
            second = root / "group-b" / "paper.txt"
            third = root / "another-root" / "group-a" / "paper.txt"
            existing = {}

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


if __name__ == "__main__":
    unittest.main()
