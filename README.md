ScanSlashScan your paper. Slash the matches. Submit clean.A local 5-layer plagiarism and paraphrase detection tool. Free, offline, and unlimited—no per-word credits or cloud uploads.Why ScanSlash?ProblemScanSlashInstitutional Turnitin checks are capped (2–3 per paper)Unlimited local runsExpensive subscriptions for basic checksFree — runs locally on CPUCannot check against your own past workCustom corpus — compare against any local .txt filesExact matchers miss reworded sentencesSemantic layer (all-MiniLM-L6-v2) catches paraphrasesRequires uploading drafts to third-party servers100% offline after initial model downloadHow It WorksSubmission Text
       │
       ▼
  1. N-gram (5-word Jaccard)   ──► Exact & near-exact matches
       │
       ▼
  2. MinHash + LSH             ──► Fast candidate retrieval
       │
       ▼
  3. TF-IDF (1–2 grams)        ──► Shared vocabulary & phrasing
       │
       ▼
  4. Semantic (MiniLM)         ──► Reworded sentences & paraphrases
       │
       ▼
  5. Stylistic (TTR + POS)     ──► Writing voice & sentence cadence
       │
       ▼
  FUSION SCORE (0–100%)
$$\text{Score} = (0.30 \cdot S_{\text{sem}} + 0.25 \cdot S_{\text{ngram}} + 0.20 \cdot S_{\text{tfidf}} + 0.15 \cdot S_{\text{minhash}} + 0.10 \cdot S_{\text{style}}) \times 100$$Quick StartRequirements: Python 3.10+ and ~500 MB free disk space for the MiniLM model.git clone https://github.com/gitcoder12/scanslash.git
cd scanslash
pip install -r requirements.txt
Usage# Scan against all reference files in corpus/
python check.py submissions/my_paper.txt --corpus corpus/

# Scan specific files with a custom sentence threshold
python check.py submissions/my_paper.txt --corpus corpus/ref1.txt corpus/ref2.txt --threshold 0.65
Sample OutputChecking: submissions/my_paper.txt
Corpus:   3 source(s)

Source          N-gram  MinHash  TF-IDF    Sem  Style   FINAL  Verdict
──────────────────────────────────────────────────────────────────────────────────
textbook_ch1     0.452    0.512   0.783   0.841  0.623   68.4%  MEDIUM — possible paraphrase
past_paper_24    0.000    0.081   0.042   0.213  0.412   12.3%  CLEAN
my_old_assign    0.000    0.054   0.031   0.187  0.398   10.8%  CLEAN

Flagged sentences (vs textbook_ch1, threshold=0.72):
  S3 [0.78]: "Machine learning is a subset of artificial intelligence..."
  S7 [0.74]: "Convolutional neural networks are particularly effective..."
Project Structurescanslash/
├── detector.py          # 5-layer detection engine & fusion scorer
├── check.py             # CLI runner
├── demo.ipynb           # Interactive notebook demo
├── requirements.txt     # Dependencies
├── corpus/              # Reference .txt sources
└── submissions/         # Draft papers to scan
Score GuideScoreVerdictAction$\ge 70\%$HIGHRewrite flagged sections and check citations$40\%\text{–}69\%$MEDIUMRestructure paraphrased passages$20\%\text{–}39\%$LOWVerify quotes and attributions$< 20\%$CLEANReady to submitLimitations & RoadmapCurrent scope: English .txt files compared against your local corpus/ folder (pre-submission QA tool, not a replacement for Turnitin).Planned: Direct .pdf/.tex extraction, batch scanning, Gradio/Streamlit UI, and AST code comparison.License & CitationMIT License. Built by Dharavath Satvik.@software{scanslash2026,
  title  = {ScanSlash: A 5-Layer Hybrid Plagiarism Detection System},
  author = {Dharavath, Satvik},
  year   = {2026},
  url    = {https://github.com/gitcoder12/scanslash}
}
