# Turnitin comparison and ScanSlash methodology

This page separates publicly documented Turnitin behaviour from ScanSlash's independent implementation.

## What Turnitin publicly describes

Turnitin's Similarity Report compares a submission with sources selected for the assignment. Its public documentation describes source collections including:

- Current and archived Internet content.
- Previously submitted student work (depending on the account/repository settings).
- Academic publications, periodicals and other licensed publisher content.

Turnitin displays matching text, source details and an overall percentage. Its documentation explicitly says the percentage is a similarity measure, not a plagiarism verdict. Correctly quoted or cited text may still appear as a match; educators must interpret source context.

Turnitin also publicly describes filtering/excluding items such as quotations and bibliography material, and tools for reviewing suspicious text manipulation. The full proprietary matching implementation and complete licensed source corpus are not public.

Turnitin's AI Writing Report is a separate product capability. Turnitin says its AI indicator is distinct from the Similarity Score, may be inaccurate, and should not be the sole basis for adverse action against a student.

Official references:
- [Does Turnitin check for plagiarism?](https://helpcenter.turnitin.com/hc/en-us/articles/27811925295501-Does-Turnitin-check-for-plagiarism-and-what-is-a-good-Similarity-score)
- [Turnitin Similarity product overview](https://in.turnitin.com/products/similarity/)
- [Understanding the Similarity Score](https://guides.turnitin.com/hc/en-us/articles/23435833938701-Understanding-the-similarity-score)
- [Similarity filters and exclusions](https://guides.turnitin.com/hc/en-us/articles/23476785544973-Managing-filters-and-exclusions-in-the-Similarity-Report)
- [AI Writing Report guidance](https://guides.turnitin.com/hc/en-us/articles/22774058814093-Using-the-AI-Writing-Report)

## What ScanSlash implements in v0.2

- Extracts selectable text from PDF, DOCX, TXT, Markdown and LaTeX files.
- Compares a submission with files supplied by the user in a local corpus.
- Finds contiguous exact phrases above a configurable minimum word count.
- Reports exact matched word positions in both the submission and the local source.
- Calculates a transparent **local exact-phrase coverage** percentage using unique matched submission words divided by submission word count.
- Performs lightweight citation-marker presence checks.
- Flags invisible/control-format Unicode characters for manual inspection.
- Exports JSON and self-contained HTML reports.

The overall local coverage calculation uses the union of matched submission word positions, so a word matched by several sources is not counted multiple times.

## What ScanSlash does not claim

- It does not search Turnitin's student-paper repository, licensed journals, publisher databases or a global archived web index.
- It does not reproduce Turnitin's proprietary matching algorithms or scores.
- It does not determine plagiarism or academic misconduct.
- It does not provide an AI-generated-text percentage or claim to identify an author's use of AI.
- It does not verify that citations identify real, accessible sources.
- It does not OCR image-only PDFs in this release.

## Interpretation guidance

A match is a review lead, not a conclusion. A reviewer should inspect the matched source and consider quotation marks, citations, common terminology, assignment templates, methods sections, and the academic context. A low local match percentage only means few exact phrases were found in the supplied corpus; it does not prove originality against sources that were not supplied.
