"""Explainable, local-corpus text similarity review.

The reported percentage is exact-phrase coverage against only the reference
files supplied by the user. It is not a Turnitin score or a plagiarism verdict.
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass

_WORD_RE = re.compile(r"[\w]+(?:['’][\w]+)?", re.UNICODE)
_AUTHOR_NAME = r"[A-Z][A-Za-zÀ-ÿ'’-]+"
_AUTHOR_YEAR_ENTRY_RE = re.compile(
    rf"{_AUTHOR_NAME}"
    rf"(?:\s+(?:&|and)\s+{_AUTHOR_NAME}|\s+et\s+al\.?)?"
    r",?\s+(?:19|20)\d{2}[a-z]?"
)
_AUTHOR_YEAR_GROUP_RE = re.compile(
    rf"\(\s*{_AUTHOR_YEAR_ENTRY_RE.pattern}"
    rf"(?:\s*;\s*{_AUTHOR_YEAR_ENTRY_RE.pattern})*\s*\)"
)
_NUMBERED_CITATION_RE = re.compile(
    r"\[\s*\d{1,3}(?:\s*(?:[-–]\s*\d{1,3}|,\s*\d{1,3}))*\s*\]"
)
_REFERENCES_HEADING_RE = re.compile(
    r"(?im)^\s*(?:#{1,6}\s+|\d+(?:\.\d+)*\.?\s+)?"
    r"(references|bibliography|works cited|literature cited)\s*:?\s*$"
)
_LATEX_REFERENCES_RE = re.compile(
    r"(?i)\\(?:section\*?|chapter\*?)\s*\{\s*"
    r"(?:references|bibliography|works cited|literature cited)\s*\}"
    r"|\\begin\{thebibliography\}"
    r"|\\bibliography\{[^}]+\}"
    r"|\\printbibliography\b"
)
MAX_TOKENS_PER_DOCUMENT = 100_000
MAX_REFERENCE_SOURCES = 500
MAX_ALIGNMENT_PAIRS = 200_000
MAX_EXCERPT_CHARS = 500


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return [match.group(0).replace("’", "'") for match in _WORD_RE.finditer(normalized)]


def _truncate_excerpt(excerpt: str, limit: int = MAX_EXCERPT_CHARS) -> str:
    if len(excerpt) <= limit:
        return excerpt
    return f"{excerpt[: limit - 3].rstrip()}..."


@dataclass(frozen=True)
class Match:
    source_id: str
    match_type: str
    submission_word_start: int
    submission_word_end: int
    source_word_start: int
    source_word_end: int
    matched_words: int
    excerpt: str


@dataclass(frozen=True)
class SourceReview:
    source_id: str
    exact_matched_words: int
    exact_match_percent: float
    exact_matches: int


@dataclass
class ReviewReport:
    document_name: str
    word_count: int
    local_match_rate_percent: float
    exact_matched_words: int
    sources_checked: int
    source_reviews: list[SourceReview]
    matches: list[Match]
    citation_review: dict
    integrity_flags: list[dict]
    notices: list[str]

    def to_dict(self) -> dict:
        return {
            "product": "ScanSlash",
            "report_version": "0.2",
            "document_name": self.document_name,
            "word_count": self.word_count,
            "local_corpus_exact_match_rate_percent": self.local_match_rate_percent,
            "exact_matched_words": self.exact_matched_words,
            "sources_checked": self.sources_checked,
            "source_reviews": [asdict(item) for item in self.source_reviews],
            "matches": [asdict(item) for item in self.matches],
            "citation_review": self.citation_review,
            "document_integrity_flags": self.integrity_flags,
            "notices": self.notices,
            "interpretation": (
                "This is an exact-phrase coverage measure against only the local "
                "reference files supplied for this run. It is not a global-web or "
                "Turnitin similarity score and is not a plagiarism finding."
            ),
        }


def _exact_matches(
    submission: str,
    source_id: str,
    source: str,
    minimum_phrase_words: int,
    sub_tokens: list[str] | None = None,
) -> tuple[list[Match], set[int]]:
    if sub_tokens is None:
        sub_tokens = tokenize(submission)
    src_tokens = tokenize(source)
    k = max(3, minimum_phrase_words)
    if len(sub_tokens) > MAX_TOKENS_PER_DOCUMENT:
        raise ValueError(
            f"Submission exceeds the {MAX_TOKENS_PER_DOCUMENT:,}-word processing limit."
        )
    if len(src_tokens) > MAX_TOKENS_PER_DOCUMENT:
        raise ValueError(
            f"Reference source '{source_id}' exceeds the "
            f"{MAX_TOKENS_PER_DOCUMENT:,}-word processing limit."
        )
    if len(sub_tokens) < k or len(src_tokens) < k:
        return [], set()

    source_positions: dict[tuple[str, ...], list[int]] = defaultdict(list)
    for j in range(len(src_tokens) - k + 1):
        source_positions[tuple(src_tokens[j : j + k])].append(j)

    # Repetitive text can create quadratic alignment candidates; stop before
    # building an unbounded map.
    diagonals: dict[int, set[int]] = defaultdict(set)
    alignment_pairs = 0
    for i in range(len(sub_tokens) - k + 1):
        phrase = tuple(sub_tokens[i : i + k])
        matching_positions = source_positions.get(phrase, ())
        alignment_pairs += len(matching_positions)
        if alignment_pairs > MAX_ALIGNMENT_PAIRS:
            raise ValueError(
                f"Reference source '{source_id}' exceeds the exact-match "
                f"alignment budget ({MAX_ALIGNMENT_PAIRS:,} candidate pairs). "
                "Use a smaller or less repetitive reference source."
            )
        for j in matching_positions:
            diagonals[j - i].add(i)

    candidates: list[tuple[int, int, int]] = []
    for offset, starts in diagonals.items():
        ordered = sorted(starts)
        if not ordered:
            continue
        run_start = previous = ordered[0]
        for current in ordered[1:] + [None]:
            if current is not None and current == previous + 1:
                previous = current
                continue
            run_end = previous + k
            if run_end - run_start >= k:
                candidates.append((run_start, run_end, offset))
            if current is not None:
                run_start = previous = current

    # Prefer the longest alignment first and avoid counting the same submission
    # words more than once for a single source.
    candidates.sort(key=lambda item: (-(item[1] - item[0]), item[0], item[2]))
    covered: set[int] = set()
    matches: list[Match] = []
    for start, end, offset in candidates:
        positions = set(range(start, end))
        if len(positions & covered) / len(positions) > 0.25:
            continue
        covered.update(positions)
        excerpt = _truncate_excerpt(" ".join(sub_tokens[start:end]))
        matches.append(
            Match(
                source_id=source_id,
                match_type="exact_phrase",
                submission_word_start=start + 1,
                submission_word_end=end,
                source_word_start=start + offset + 1,
                source_word_end=end + offset,
                matched_words=end - start,
                excerpt=excerpt,
            )
        )

    matches.sort(key=lambda item: item.submission_word_start)
    return matches, covered


def citation_review(text: str) -> dict:
    """Lightweight presence checks; this does not validate citation correctness."""
    author_year_count = sum(
        len(_AUTHOR_YEAR_ENTRY_RE.findall(group.group(0)))
        for group in _AUTHOR_YEAR_GROUP_RE.finditer(text)
    )
    numbered = _NUMBERED_CITATION_RE.findall(text)
    references_heading = bool(
        _REFERENCES_HEADING_RE.search(text) or _LATEX_REFERENCES_RE.search(text)
    )
    marker_count = author_year_count + len(numbered)
    notes = []
    if not marker_count:
        notes.append("No common author-year or numbered in-text citation markers were detected.")
    if not references_heading:
        notes.append("No conventional References/Bibliography heading was detected.")
    if marker_count and not references_heading:
        notes.append("In-text citation markers exist, but a reference-list heading was not found.")
    return {
        "author_year_markers": author_year_count,
        "numbered_markers": len(numbered),
        "references_heading_found": references_heading,
        "notes": notes,
        "scope": "Presence-only heuristic; it does not verify source existence or citation style correctness.",
    }


def integrity_review(text: str) -> list[dict]:
    """Report invisible/control format characters without treating them as proof of misconduct."""
    flags = []
    for index, char in enumerate(text):
        category = unicodedata.category(char)
        if category == "Cf" or (category == "Cc" and char not in "\n\r\t"):
            flags.append(
                {
                    "character_index": index,
                    "codepoint": f"U+{ord(char):04X}",
                    "unicode_name": unicodedata.name(char, "UNKNOWN"),
                    "category": category,
                    "note": "Review this character in context; it may be legitimate formatting.",
                }
            )
    return flags


def review_document(
    document_name: str,
    submission: str,
    sources: dict[str, str],
    minimum_phrase_words: int = 8,
) -> ReviewReport:
    if (
        isinstance(minimum_phrase_words, bool)
        or not isinstance(minimum_phrase_words, int)
        or minimum_phrase_words < 3
    ):
        raise ValueError("minimum_phrase_words must be an integer of at least 3.")
    if not isinstance(submission, str) or not submission.strip():
        raise ValueError("Submission contains no readable text.")
    if not isinstance(sources, dict):
        raise ValueError("sources must be a mapping of source names to text.")
    if len(sources) > MAX_REFERENCE_SOURCES:
        raise ValueError(
            f"Reference corpus exceeds the {MAX_REFERENCE_SOURCES}-source limit."
        )
    for source_id, source_text in sources.items():
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("Every source must have a non-empty string identifier.")
        if not isinstance(source_text, str):
            raise ValueError(f"Reference source '{source_id}' must contain text.")

    sub_tokens = tokenize(submission)
    word_count = len(sub_tokens)
    if word_count > MAX_TOKENS_PER_DOCUMENT:
        raise ValueError(
            f"Submission exceeds the {MAX_TOKENS_PER_DOCUMENT:,}-word processing limit."
        )

    all_matches: list[Match] = []
    all_covered: set[int] = set()
    source_reviews: list[SourceReview] = []

    for source_id, source_text in sources.items():
        matches, covered = _exact_matches(
            submission,
            source_id,
            source_text,
            minimum_phrase_words,
            sub_tokens=sub_tokens,
        )
        all_matches.extend(matches)
        all_covered.update(covered)
        source_reviews.append(
            SourceReview(
                source_id=source_id,
                exact_matched_words=len(covered),
                exact_match_percent=round((len(covered) / word_count) * 100, 2) if word_count else 0.0,
                exact_matches=len(matches),
            )
        )

    source_reviews.sort(
        key=lambda item: (-item.exact_matched_words, item.source_id.casefold())
    )
    all_matches.sort(
        key=lambda item: (item.submission_word_start, item.source_id.casefold())
    )
    notices = [
        "Only the reference documents supplied for this run were searched.",
        "Common phrases, quotations, references and correctly cited text may still match.",
        "A human must review each match and its source context; ScanSlash does not decide plagiarism.",
        "No AI-authorship percentage is produced by this release.",
    ]
    if not sources:
        notices.append("No reference sources were supplied; similarity coverage is not available.")

    return ReviewReport(
        document_name=document_name,
        word_count=word_count,
        local_match_rate_percent=round((len(all_covered) / word_count) * 100, 2) if word_count else 0.0,
        exact_matched_words=len(all_covered),
        sources_checked=len(sources),
        source_reviews=source_reviews,
        matches=all_matches,
        citation_review=citation_review(submission),
        integrity_flags=integrity_review(submission),
        notices=notices,
    )


def render_html(report: ReviewReport) -> str:
    """Render a self-contained HTML report with escaped document text."""
    from html import escape

    rows = []
    for match in report.matches:
        rows.append(
            "<tr>"
            f"<td>{escape(match.source_id)}</td>"
            f"<td>{match.submission_word_start}–{match.submission_word_end}</td>"
            f"<td>{match.source_word_start}–{match.source_word_end}</td>"
            f"<td>{match.matched_words}</td>"
            f"<td><code>{escape(match.excerpt)}</code></td>"
            "</tr>"
        )
    source_rows = [
        "<tr>"
        f"<td>{escape(item.source_id)}</td>"
        f"<td>{item.exact_matched_words}</td>"
        f"<td>{item.exact_match_percent:.2f}%</td>"
        f"<td>{item.exact_matches}</td>"
        "</tr>"
        for item in report.source_reviews
    ]
    notices = "".join(f"<li>{escape(item)}</li>" for item in report.notices)
    citation_notes = "".join(
        f"<li>{escape(item)}</li>" for item in report.citation_review["notes"]
    ) or "<li>No citation-presence warnings.</li>"
    integrity = "".join(
        f"<li>{escape(flag['codepoint'])} {escape(flag['unicode_name'])} "
        f"at character {flag['character_index']}</li>"
        for flag in report.integrity_flags
    ) or "<li>No invisible/control format characters detected.</li>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>ScanSlash review — {escape(report.document_name)}</title>
<style>
body{{font:16px/1.55 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#20242b}}
h1,h2{{line-height:1.2}} .metric{{display:inline-block;padding:1rem;margin:.3rem;background:#f2f5f8;border-radius:10px}}
table{{width:100%;border-collapse:collapse;margin:1rem 0}}th,td{{border:1px solid #d9dee5;padding:.55rem;text-align:left;vertical-align:top}}
code{{white-space:pre-wrap;overflow-wrap:anywhere}} .notice{{background:#fff8e7;padding:1rem;border-radius:8px}}
</style></head><body>
<h1>ScanSlash Academic Similarity Review</h1>
<p><strong>Document:</strong> {escape(report.document_name)}</p>
<div class="metric"><strong>{report.local_match_rate_percent:.2f}%</strong><br>Local exact-phrase coverage</div>
<div class="metric"><strong>{report.exact_matched_words}</strong><br>Matched words</div>
<div class="metric"><strong>{report.word_count}</strong><br>Document words</div>
<div class="metric"><strong>{report.sources_checked}</strong><br>Local sources checked</div>
<div class="notice"><strong>Interpretation:</strong> This percentage measures exact phrase coverage against only the local reference files supplied for this run. It is not a Turnitin score, global-web search, plagiarism finding or AI-authorship score.</div>
<h2>Source overview</h2><table><thead><tr><th>Source</th><th>Matched words</th><th>Coverage of submission</th><th>Match groups</th></tr></thead>
<tbody>{''.join(source_rows) or '<tr><td colspan="4">No sources available.</td></tr>'}</tbody></table>
<h2>Exact phrase matches</h2><table><thead><tr><th>Source</th><th>Submission word positions</th><th>Source word positions</th><th>Words</th><th>Matched excerpt</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="5">No exact phrase matches at the configured minimum length.</td></tr>'}</tbody></table>
<h2>Citation presence review</h2><p>Author-year markers: {report.citation_review['author_year_markers']} · Numbered markers: {report.citation_review['numbered_markers']} · References heading: {report.citation_review['references_heading_found']}</p><ul>{citation_notes}</ul>
<h2>Document integrity review</h2><ul>{integrity}</ul>
<h2>Important notes</h2><ul>{notices}</ul>
</body></html>"""
