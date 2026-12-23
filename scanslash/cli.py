"""Command-line interface for ScanSlash."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .documents import DocumentReadError, discover_documents, extract_text
from .engine import review_document, render_html

MAX_CORPUS_FILES = 500
MAX_CORPUS_TOTAL_BYTES = 100 * 1024 * 1024


def unique_source_label(source_path: Path, existing: dict[str, str]) -> str:
    """Return a stable source label without silently replacing duplicate names."""
    label = source_path.name
    if label not in existing:
        return label

    base_label = f"{source_path.parent.name}/{source_path.name}"
    label = base_label
    suffix = 2
    while label in existing:
        label = f"{base_label} ({suffix})"
        suffix += 1
    return label


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scanslash",
        description="Review a paper against a user-provided local reference corpus.",
    )
    parser.add_argument("paper", help="Paper to review (.pdf, .docx, .txt, .md, .tex)")
    parser.add_argument(
        "--corpus", nargs="+", required=True,
        help="Reference files and/or folders. Directories are searched recursively.",
    )
    parser.add_argument(
        "--min-phrase-words", type=int, default=8,
        help="Minimum exact phrase length to flag (default: 8).",
    )
    parser.add_argument("--json-out", help="Write machine-readable JSON report to this path.")
    parser.add_argument("--html-out", help="Write a self-contained HTML review report to this path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        paper_path = Path(args.paper)
        paper_text = extract_text(paper_path)
        source_paths = discover_documents(args.corpus, exclude=paper_path)
        if not source_paths:
            parser.error("No readable reference files found in the supplied --corpus paths.")
        if len(source_paths) > MAX_CORPUS_FILES:
            raise DocumentReadError(
                f"Reference corpus contains {len(source_paths)} files; "
                f"the limit is {MAX_CORPUS_FILES}."
            )

        total_corpus_bytes = sum(path.stat().st_size for path in source_paths)
        if total_corpus_bytes > MAX_CORPUS_TOTAL_BYTES:
            raise DocumentReadError(
                "Reference corpus exceeds the 100 MB total processing limit."
            )

        sources = {}
        for source_path in source_paths:
            label = unique_source_label(source_path, sources)
            sources[label] = extract_text(source_path)

        report = review_document(
            paper_path.name, paper_text, sources,
            minimum_phrase_words=args.min_phrase_words,
        )

        print(f"\nScanSlash review: {report.document_name}")
        print(f"Words: {report.word_count} | Local sources checked: {report.sources_checked}")
        print(
            f"Local exact-phrase coverage: {report.local_match_rate_percent:.2f}% "
            f"({report.exact_matched_words} matched words)"
        )
        print("\nSOURCE                         MATCHED WORDS   COVERAGE   GROUPS")
        print("-" * 76)
        for item in report.source_reviews:
            print(
                f"{item.source_id[:28]:<28} "
                f"{item.exact_matched_words:>12} "
                f"{item.exact_match_percent:>9.2f}% "
                f"{item.exact_matches:>8}"
            )
        print(f"\nExact phrase match groups: {len(report.matches)}")
        for match in report.matches[:30]:
            print(
                f"- {match.source_id} | submission words "
                f"{match.submission_word_start}-{match.submission_word_end} | "
                f"source words {match.source_word_start}-{match.source_word_end}\n"
                f"  {match.excerpt}"
            )
        if len(report.matches) > 30:
            print(f"... {len(report.matches) - 30} additional match groups in the report.")

        print(
            "\nCitation markers: "
            f"{report.citation_review['author_year_markers']} author-year, "
            f"{report.citation_review['numbered_markers']} numbered"
        )
        print(f"References heading found: {report.citation_review['references_heading_found']}")
        print(f"Invisible/control characters flagged: {len(report.integrity_flags)}")
        print("\nInterpretation: local-corpus matching only; this is not a plagiarism verdict.")

        if args.json_out:
            output = Path(args.json_out)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            print(f"JSON report: {output}")
        if args.html_out:
            output = Path(args.html_out)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(render_html(report), encoding="utf-8")
            print(f"HTML report: {output}")
        return 0
    except (DocumentReadError, OSError, ValueError) as exc:
        print(f"ScanSlash error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
