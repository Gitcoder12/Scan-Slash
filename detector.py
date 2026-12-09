"""
ScanSlash — 5-Layer Hybrid Plagiarism Detection Engine
"""

import re
import numpy as np
from collections import Counter
from dataclasses import dataclass
from typing import List, Dict, Tuple

from datasketch import MinHash, MinHashLSH
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sentence_transformers import SentenceTransformer
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import sent_tokenize, word_tokenize
from nltk import pos_tag

nltk.download('punkt', quiet=True)
nltk.download('punkt_tab', quiet=True)
nltk.download('averaged_perceptron_tagger', quiet=True)
nltk.download('averaged_perceptron_tagger_eng', quiet=True)
nltk.download('stopwords', quiet=True)

STOP_WORDS = set(stopwords.words('english'))


def preprocess(text: str) -> str:
    text = text.lower()
    text = re.sub(r'[^\w\s]', '', text)
    words = [w for w in text.split() if w not in STOP_WORDS and len(w) > 2]
    return ' '.join(words)


def shingles(text: str, k: int = 5) -> set:
    tokens = text.split()
    if len(tokens) < k:
        return {' '.join(tokens)} if tokens else set()
    return {' '.join(tokens[i:i + k]) for i in range(len(tokens) - k + 1)}


def ngram_similarity(text_a: str, text_b: str, k: int = 5) -> float:
    s_a = shingles(preprocess(text_a), k)
    s_b = shingles(preprocess(text_b), k)
    if not s_a or not s_b:
        return 0.0
    return len(s_a & s_b) / len(s_a | s_b)


def minhash_signature(text: str, num_perm: int = 128) -> MinHash:
    m = MinHash(num_perm=num_perm)
    for s in shingles(preprocess(text), k=5):
        m.update(s.encode('utf-8'))
    return m


def minhash_similarity(sig_a: MinHash, sig_b: MinHash) -> float:
    return sig_a.jaccard(sig_b)


class LSHIndex:
    def __init__(self, threshold: float = 0.3, num_perm: int = 128):
        self.lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
        self.signatures: Dict[str, MinHash] = {}

    def add(self, doc_id: str, text: str):
        sig = minhash_signature(text)
        self.signatures[doc_id] = sig
        self.lsh.insert(doc_id, sig)

    def query(self, text: str) -> List[str]:
        sig = minhash_signature(text)
        return self.lsh.query(sig)


def tfidf_similarity(text_a: str, text_b: str) -> float:
    vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2))
    try:
        tfidf = vectorizer.fit_transform([preprocess(text_a), preprocess(text_b)])
        return float(cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0])
    except ValueError:
        return 0.0


class SemanticEngine:
    def __init__(self, model_name: str = 'all-MiniLM-L6-v2'):
        self.model = SentenceTransformer(model_name)

    def sentence_similarities(self, text_a: str, text_b: str) -> np.ndarray:
        sents_a = sent_tokenize(text_a)
        sents_b = sent_tokenize(text_b)
        if not sents_a or not sents_b:
            return np.array([])
        emb_a = self.model.encode(sents_a, convert_to_tensor=True)
        emb_b = self.model.encode(sents_b, convert_to_tensor=True)
        scores = []
        for i in range(len(sents_a)):
            sim = cosine_similarity(emb_a[i:i + 1], emb_b)[0]
            scores.append(float(sim.max()))
        return np.array(scores)

    def overall(self, text_a: str, text_b: str) -> float:
        scores = self.sentence_similarities(text_a, text_b)
        return float(np.mean(scores)) if len(scores) else 0.0


def stylistic_features(text: str) -> Dict[str, float]:
    words = word_tokenize(text.lower())
    sentences = sent_tokenize(text)
    ttr = len(set(words)) / len(words) if words else 0
    avg_sent_len = np.mean([len(s.split()) for s in sentences]) if sentences else 0
    try:
        pos_tags_list = pos_tag(words)
        pos_counts = Counter(tag[:2] for _, tag in pos_tags_list)
        total = len(pos_tags_list) or 1
        pos_dist = {
            'NN': pos_counts.get('NN', 0) / total,
            'VB': pos_counts.get('VB', 0) / total,
            'JJ': pos_counts.get('JJ', 0) / total,
            'RB': pos_counts.get('RB', 0) / total,
        }
    except Exception:
        pos_dist = {'NN': 0, 'VB': 0, 'JJ': 0, 'RB': 0}
    return {
        'ttr': ttr,
        'avg_sentence_length': avg_sent_len,
        **{f'pos_{k}': v for k, v in pos_dist.items()}
    }


def stylistic_similarity(text_a: str, text_b: str) -> float:
    f_a = stylistic_features(text_a)
    f_b = stylistic_features(text_b)
    keys = list(f_a.keys())
    vals_a = np.array([f_a[k] for k in keys], dtype=float)
    vals_b = np.array([f_b[k] for k in keys], dtype=float)
    ranges = np.ptp(np.vstack([vals_a, vals_b]), axis=0)
    ranges[ranges == 0] = 1.0
    norm_a = vals_a / ranges
    norm_b = vals_b / ranges
    dist = np.linalg.norm(norm_a - norm_b)
    return max(0.0, 1.0 - dist / np.sqrt(len(keys)))


@dataclass
class PlagiarismResult:
    source_id: str
    ngram_score: float
    minhash_score: float
    tfidf_score: float
    semantic_score: float
    stylistic_score: float
    final_score: float
    verdict: str

    def __str__(self):
        return (f"{self.source_id:<15} N-gram={self.ngram_score:.3f} "
                f"MinHash={self.minhash_score:.3f} TF-IDF={self.tfidf_score:.3f} "
                f"Semantic={self.semantic_score:.3f} Style={self.stylistic_score:.3f} "
                f"-> {self.final_score:.1f}% [{self.verdict}]")


class PlagiarismDetector:
    WEIGHTS = {
        'semantic': 0.30,
        'ngram': 0.25,
        'tfidf': 0.20,
        'minhash': 0.15,
        'stylistic': 0.10,
    }

    def __init__(self, lsh_threshold: float = 0.3):
        self.lsh_index = LSHIndex(threshold=lsh_threshold)
        self.semantic_engine = SemanticEngine()
        self._corpus: Dict[str, str] = {}

    def add_source(self, source_id: str, text: str):
        self.lsh_index.add(source_id, text)
        self._corpus[source_id] = text

    def check(self, submission: str) -> List[PlagiarismResult]:
        candidates = self.lsh_index.query(submission)
        if not candidates:
            candidates = list(self._corpus.keys())
        sub_sig = minhash_signature(submission)
        results = []
        for src_id in candidates:
            src_text = self._corpus.get(src_id)
            if src_text is None:
                continue
            scores = {
                'ngram': ngram_similarity(submission, src_text),
                'minhash': minhash_similarity(sub_sig, self.lsh_index.signatures[src_id]),
                'tfidf': tfidf_similarity(submission, src_text),
                'semantic': self.semantic_engine.overall(submission, src_text),
                'stylistic': stylistic_similarity(submission, src_text),
            }
            final = sum(self.WEIGHTS[k] * scores[k] for k in scores) * 100
            if final >= 70:
                verdict = "HIGH"
            elif final >= 40:
                verdict = "MEDIUM"
            elif final >= 20:
                verdict = "LOW"
            else:
                verdict = "CLEAN"
            results.append(PlagiarismResult(
                source_id=src_id,
                ngram_score=scores['ngram'],
                minhash_score=scores['minhash'],
                tfidf_score=scores['tfidf'],
                semantic_score=scores['semantic'],
                stylistic_score=scores['stylistic'],
                final_score=round(final, 2),
                verdict=verdict,
            ))
        results.sort(key=lambda r: r.final_score, reverse=True)
        return results

    def flag_sentences(self, submission: str, source: str, threshold: float = 0.72) -> List[Tuple[int, float, str]]:
        sents_sub = sent_tokenize(submission)
        sents_src = sent_tokenize(source)
        if not sents_sub or not sents_src:
            return []
        emb_sub = self.semantic_engine.model.encode(sents_sub, convert_to_tensor=True)
        emb_src = self.semantic_engine.model.encode(sents_src, convert_to_tensor=True)
        flagged = []
        for i, sent in enumerate(sents_sub):
            sim = cosine_similarity(emb_sub[i:i + 1], emb_src)[0].max()
            if sim >= threshold:
                flagged.append((i + 1, float(sim), sent))
        return flagged   