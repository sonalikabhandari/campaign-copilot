"""Playbook search: finds the closest chunks to a question, or says no guidance was found."""
import csv
import hashlib
from pathlib import Path
import numpy as np

MODEL = "BAAI/bge-small-en-v1.5"          # free, runs locally, no API key
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
MIN_SCORE = 0.628                         # chosen on 12 practice questions, see run_test.py
CHUNKS = Path(__file__).with_name("knowledge_chunks.csv")
SAVED = Path(__file__).with_name("chunk_vectors.npz")


def load_model():
    from fastembed import TextEmbedding
    return TextEmbedding(MODEL)


class Library:
    def __init__(self, model=None):
        self.model = model or load_model()
        with open(CHUNKS, encoding="utf-8-sig") as f:
            self.chunks = list(csv.DictReader(f))
        texts = [f"{c['doc_title']}. {c['section_title']}. {c['text']}" for c in self.chunks]
        key = hashlib.sha256("|".join(texts).encode()).hexdigest()
        # Reuse the saved numbers unless a playbook changed since they were made
        if model is None and SAVED.exists() and str(np.load(SAVED)["key"]) == key:
            self.vectors = np.load(SAVED)["vectors"]
        else:
            self.vectors = self._embed(texts)
            if model is None:
                np.savez(SAVED, key=key, vectors=self.vectors)

    def _embed(self, texts):
        v = np.array(list(self.model.embed(texts)), dtype=float)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def search(self, question, min_score=MIN_SCORE, top_k=3):
        """Return up to top_k (score, chunk) pairs. An empty list means 'no guidance found'."""
        scores = self.vectors @ self._embed([QUERY_PREFIX + question])[0]
        best = np.argsort(-scores)[:top_k]
        return [(float(scores[i]), self.chunks[i]) for i in best if scores[i] >= min_score]
