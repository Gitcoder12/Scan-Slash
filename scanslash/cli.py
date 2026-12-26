"""Command-line interface for ScanSlash."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .documents import (
    SUPPORTED_EXTENSIONS,
    DocumentReadError,
    discover_documents,
    extract_text,
)
from .engine import render_html, review_document

MAX_CORPUS_FILES = 500
MAX_CORPUS_TOTAL_BYTES = 100 * 1024 * 1024

_HELP_EPILOG = """examples:
  scanslash submissions/draft.pdf --corpus corpus/
  scanslash submissions/draft.docx --corpus corpus/ --html-out reports/review.html --json-out reports/review.json
  python check.py submissions/draft.txt --corpus corpus/paper_a.pdf corpus/papers/ --min-phrase-words 10
"""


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


def _format_source_column(source_id: str, width: int = 28) -> str:
    if len(source_id) <= width:
        return source_id
    return f"{source_id[: width - 3]}..."


def _validate_corpus_inputs(corpus_args: list[str]) -> None:
    supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
    for item in corpus_args:
        path = Path(item)
        if path.is_symlink():
            raise DocumentReadError(f"Refusing to use symlinked corpus path: {path}")
        if not path.exists():
            raise DocumentReadError(f"Corpus path does not exist: {path}")
        if path.is_file() and path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise DocumentReadError(
                f"Unsupported corpus file type '{path.suffix or '[no extension]'}' "
                f"for '{path}'. Supported: {supported}"
            )


def _validate_output_path(
    output_arg: str | None,
    protected_paths: set[Path],
) -> Path | None:
    if not output_arg:
        return None
    output = Path(output_arg)
    if output.exists() and output.is_dir():
        raise DocumentReadError(f"Output path is a directory, not a file: {output}")
    if output.resolve() in protected_paths:
        raise DocumentReadError(
            f"Refusing to overwrite an input document with report output: {output}"
        )
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scanslash",
        description="Review a paper against a user-provided local reference corpus.",
        epilog=_HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "paper",
        help="Paper to review (.pdf, .docx, .txt, .md, .markdown, .tex)",
    )
    parser.add_argument(
        "--corpus",
        nargs="+",
        required=True,
        help="Reference files and/or folders. Directories are searched recursively.",
    )
    parser.add_argument(
        "--min-phrase-words",
        type=int,
        default=8,
        help="Minimum exact phrase length to flag (default: 8, minimum: 3).",
    )
    parser.add_argument(
        "--json-out",
        help="Write machine-readable JSON report to this path.",
    )
    parser.add_argument(
        "--html-out",
        help="Write a self-contained HTML review report to this path.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.min_phrase_words < 3:
            raise ValueError("minimum_phrase_words must be an integer of at least 3.")

        paper_path = Path(args.paper)
        protected_paths: set[Path] = {paper_path.resolve()}
        json_out = _validate_output_path(args.json_out, protected_paths)
        html_out = _validate_output_path(args.html_out, protected_paths)

        _validate_corpus_inputs(args.corpus)

        paper_text = extract_text(paper_path)
        source_paths = discover_documents(args.corpus, exclude=paper_path)
        if not source_paths:
            supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise DocumentReadError(
                f"No supported reference files ({supported}) found in the supplied --corpus paths "
                "(the submission paper itself is excluded). "
                "Add reference files to your corpus folder and try again."
            )

        protected_paths.update(path.resolve() for path in source_paths)
        _validate_output_path(args.json_out, protected_paths)
        _validate_output_path(args.html_out, protected_paths)

        if len(source_paths) > MAX_CORPUS_FILES:
            raise DocumentReadError(
                f"Reference corpus contains {len(source_paths)} files; "
                f"the limit is {MAX_CORPUS_FILES}."
            )

        total_corpus_bytes = sum(path.stat().st_size for path in source_paths)
        if total_corpus_bytes > MAX_CORPUS_TOTAL_BYTES:
            limit_mb = MAX_CORPUS_TOTAL_BYTES // (1024 * 1024)
            raise DocumentReadError(
                f"Reference corpus exceeds the {limit_mb} MB total processing limit."
            )

        sources: dict[str, str] = {}
        for source_path in source_paths:
            label = unique_source_label(source_path, sources)
            sources[label] = extract_text(source_path)

        report = review_document(
            paper_path.name,
            paper_text,
            sources,
            minimum_phrase_words=args.min_phrase_words,
        )

        print(f"\nScanSlash review: {report.document_name}")
        print(f"Words: {report.word_count} | Local sources checked: {report.sources_checked}")
        print(
            f"Local exact-phrase coverage: {report.local_match_rate_percent:.2f}% "
            f"({report.exact_matched_words} matched words)"
        )
        print(f"\n{'SOURCE':<28} {'MATCHED WORDS':>13} {'COVERAGE':>10} {'GROUPS':>8}")
        print("-" * 62)
        for item in report.source_reviews:
            print(
                f"{_format_source_column(item.source_id):<28} "
                f"{item.exact_matched_words:>13} "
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

        if json_out:
            json_out.parent.mkdir(parents=True, exist_ok=True)
            json_out.write_text(
                json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            print(f"JSON report: {json_out}")
        if html_out:
            html_out.parent.mkdir(parents=True, exist_ok=True)
            html_out.write_text(render_html(report), encoding="utf-8")
            print(f"HTML report: {html_out}")
        return 0
    except (DocumentReadError, OSError, ValueError) as exc:
        print(f"ScanSlash error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
