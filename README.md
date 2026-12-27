# ScanSlash

**A free, local-first academic similarity review tool.**

ScanSlash reviews a paper against a reference corpus that you provide. It extracts text from common paper formats, highlights exact phrase overlaps, reports source locations, checks for common citation markers, flags invisible/control Unicode characters, and exports an HTML or JSON report.

> **Important:** ScanSlash is not Turnitin, does not access Turnitin's private student-paper or licensed-publication databases, and does not decide whether plagiarism occurred. Its percentage is local-corpus exact-phrase coverage only. It is not a global similarity score, a plagiarism score, or an AI-authorship score.

## What it can review

| Format | Support | Notes |
|---|---|---|
| PDF | Yes | Selectable text; image-only/scanned PDFs need OCR, not included yet |
| DOCX | Yes | Paragraphs and table text |
| TXT / Markdown | Yes | UTF-8 |
| LaTeX (`.tex`) | Yes | Source text is compared as written |

## Features

- **Local source comparison:** compare a submission against files and folders you choose.
- **Exact phrase matching:** find contiguous phrase overlaps with configurable minimum length.
- **Source traceability:** show matching excerpts and word positions in the paper and source.
- **Transparent local coverage:** unique matched words divided by document word count.
- **Citation presence review:** find common author-year and numbered citation markers, plus a References/Bibliography heading.
- **Document integrity checks:** flag invisible and control-format Unicode characters for manual review.
- **Reports:** export self-contained HTML and machine-readable JSON.
- **Privacy-first workflow:** documents are processed locally; ScanSlash does not upload papers to a ScanSlash server.

## Quick start — Windows PowerShell

```powershell
git clone https://github.com/Gitcoder12/Scan-Slash.git
cd Scan-Slash

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e .
```

You can also install dependencies with `python -m pip install -r requirements.txt`.

## Prepare your folders

```text
Scan-Slash/
├── corpus/          # reference sources you are allowed to use
├── submissions/     # your own draft papers
└── reports/         # generated reports (keep private)
```

Do not commit private papers or confidential reference documents. The `.gitignore` excludes local corpus/submission text files and generated reports by default.

## Run a review

Compare one paper against every supported file inside `corpus/` (including subfolders):

```powershell
python check.py submissions/APOISR.txt --corpus corpus/ --json-out reports/APOISR.json --html-out reports/APOISR.html
```

PDF and Word examples:

```powershell
python check.py submissions/research_paper.pdf --corpus corpus/ --html-out reports/review.html
python check.py submissions/research_paper.docx --corpus corpus/ --json-out reports/review.json
```

Compare against specific files or multiple folders:

```powershell
python check.py submissions/APOISR.txt --corpus corpus/book.txt corpus/paper_a.pdf corpus/papers/
```

Increase the minimum exact phrase length (default: 8 words):

```powershell
python check.py submissions/APOISR.txt --corpus corpus/ --min-phrase-words 10
```

After installation, the console command is also available:

```powershell
scanslash submissions/APOISR.txt --corpus corpus/ --html-out reports/review.html
```

## Understand the report

- **Local exact-phrase coverage:** percentage of submission words that belong to exact contiguous phrase matches found in the supplied corpus.
- **Matched words:** unique submission word positions covered by exact matches. A submission word is not double-counted in the overall percentage if several sources match it.
- **Source coverage:** matched submission words for one source divided by the submission word count.
- **Match locations:** one-based word positions in the submission and reference source.
- **Citation review:** presence-only checks. It does not validate the correctness or completeness of references.
- **Integrity flags:** unusual invisible/control Unicode characters. These can be legitimate; inspect them in context.

There is deliberately no automatic CLEAN / PLAGIARIZED verdict and no arbitrary acceptable-percentage threshold. Similarity needs context and human judgement.

## What does Turnitin use?

Turnitin's public documentation says its Similarity Report compares text with selected collections that can include current and archived web pages, previously submitted student papers, and academic/publisher publications. It highlights matches, shows sources and calculates the proportion of the submission that matches its database. It also supports filters such as excluding quotes and bibliography material.

Turnitin explicitly distinguishes a similarity score from a plagiarism verdict. Its AI Writing Report is separate from the Similarity Report; Turnitin warns that AI detection can be inaccurate and should not be used alone to make misconduct decisions.

ScanSlash cannot access Turnitin's private repository or reproduce its proprietary algorithms. See [docs/turnitin-and-methodology.md](docs/turnitin-and-methodology.md) for the documented comparison and boundaries.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m compileall -q scanslash check.py
```

GitHub Actions runs these checks on Python 3.10–3.13.

## Roadmap

- Quote and bibliography exclusion with position-preserving reporting.
- Sentence-level near-match review with explainable lexical evidence.
- Better reference parsing and DOI/URL presence checks.
- Scanned-PDF OCR as an explicit opt-in feature.
- Optional offline semantic review, separated from the exact-match percentage and validated on a labelled academic-text dataset.
- A local web interface for uploading and reviewing reports.
- Batch review and larger-corpus indexing.

## Processing limits

The current local processing safeguards are:

- Individual input file: 20 MiB maximum.
- Extracted document text: 1.5 million characters maximum.
- PDF: 500 pages maximum; selectable text only.
- DOCX: 50 MiB expanded archive and 2,000 archive members maximum.
- Reference corpus: 500 supported files and 100 MiB total maximum.
- Similarity matching: 100,000 tokens per document, 500 reference sources, and 200,000 exact-match alignment candidates per source.

Symlinked files and directories are excluded from recursive corpus discovery. Oversized or unusually repetitive inputs stop with an explicit error rather than silently returning an incomplete similarity report. Limits are configurable in the source for controlled local deployments.

## Privacy and responsible use

Run ScanSlash only on documents you are permitted to process. Keep source papers and reports private. This tool is intended for formative review and writing improvement, not for evading institutional checks, disguising copied text, or making unsupported accusations against students.

## License

MIT. See [LICENSE](LICENSE).

## Magazines, publishing guidance & research journals

**Scholarly-publishing and technology coverage**
- [Nature — News & Features](https://www.nature.com/news) — research publishing, integrity and scientific practice.
- [Retraction Watch](https://retractionwatch.com/) — reporting on retractions and research-integrity cases.
- [ACM Queue](https://queue.acm.org/) — practical computing and information-retrieval engineering.

**Peer-reviewed research**
- [Journal of Academic Ethics](https://link.springer.com/journal/10805) — academic integrity and research ethics.
- [Learned Publishing](https://onlinelibrary.wiley.com/journal/17414857) — scholarly communication and publishing practice.
- [Information Processing & Management](https://www.sciencedirect.com/journal/information-processing-and-management) — information retrieval, text processing and evaluation.

**Evidence rule:** similarity is not a plagiarism verdict, and AI-authorship detection is not established by this tool. Use transparent corpus coverage, source traceability, human review and published evaluation methods.
