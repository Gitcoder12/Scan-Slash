#!/usr/bin/env python3
import argparse
from pathlib import Path
from detector import PlagiarismDetector


def main():
    parser = argparse.ArgumentParser(description="ScanSlash - Local Plagiarism Detector")
    parser.add_argument("file", help="Your paper (.txt or .md)")
    parser.add_argument("--corpus", nargs="+", required=True,
                        help="Source files to check against")
    parser.add_argument("--threshold", type=float, default=0.72,
                        help="Sentence flag threshold (default 0.72)")
    args = parser.parse_args()

    text = Path(args.file).read_text(encoding='utf-8')
    det = PlagiarismDetector()

    for f in args.corpus:
        p = Path(f)
        if not p.exists():
            print(f"  Skipping {f} (not found)")
            continue
        det.add_source(p.stem, p.read_text(encoding='utf-8'))

    print(f"\nChecking: {args.file}")
    print(f"Corpus:   {len(det._corpus)} source(s)\n")

    results = det.check(text)

    if not results:
        print("No sources to compare against.")
        return

    print(f"{'Source':<15} {'N-gram':>7} {'MinHash':>8} {'TF-IDF':>7} {'Sem':>6} {'Style':>6} {'FINAL':>7}  Verdict")
    print("-" * 85)
    for r in results:
        print(f"{r.source_id:<15} {r.ngram_score:>7.3f} {r.minhash_score:>8.3f} "
              f"{r.tfidf_score:>7.3f} {r.semantic_score:>6.3f} {r.stylistic_score:>6.3f} "
              f"{r.final_score:>6.1f}%  {r.verdict}")

    if results and results[0].final_score >= 20:
        top = results[0]
        print(f"\nFlagged sentences (vs {top.source_id}, threshold={args.threshold}):")
        flags = det.flag_sentences(text, det._corpus[top.source_id], args.threshold)
        if not flags:
            print("  (none above threshold)")
        for line_no, score, sent in flags:
            print(f"  S{line_no} [{score:.2f}]: {sent[:90]}{'...' if len(sent) > 90 else ''}")
    print()


if __name__ == '__main__':
    main()   