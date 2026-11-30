"""Vector / document store for JDs, rubrics, module descriptions, PoC guides and KT docs.

First draft: a dependency-free TF-IDF index persisted as JSON with cosine-similarity search.
The interface (add / search / save / load) matches what a ChromaDB-backed store would expose,
so it can be swapped for dense embeddings without touching callers.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter

from skillpath.core import settings

_TOKEN = re.compile(r"[a-z][a-z0-9_+-]{1,}")
_STOP = set("the and for with from that this into over are was were will must has have use using our your a an of to in on by as at be or is it".split())


def _tok(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


class VectorStore:
    def __init__(self):
        self.docs: list[dict] = []
        self.idf: dict[str, float] = {}
        self.vecs: list[dict[str, float]] = []

    def add(self, doc_id: str, text: str, metadata: dict) -> None:
        self.docs.append({"doc_id": doc_id, "text": text, "metadata": metadata})

    def build(self) -> None:
        tokenised = [_tok(d["text"]) for d in self.docs]
        n = len(tokenised)
        df = Counter(t for toks in tokenised for t in set(toks))
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self.vecs = [self._vec(toks) for toks in tokenised]

    def _vec(self, toks: list[str]) -> dict[str, float]:
        tf = Counter(toks)
        v = {t: c * self.idf.get(t, 0.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def search(self, query: str, k: int = 3, where: dict | None = None) -> list[dict]:
        q = self._vec(_tok(query))
        scored = []
        for doc, vec in zip(self.docs, self.vecs):
            if where and any(doc["metadata"].get(a) != b for a, b in where.items()):
                continue
            score = sum(w * vec.get(t, 0.0) for t, w in q.items())
            if score > 0:
                scored.append({"doc_id": doc["doc_id"], "score": round(score, 4), "metadata": doc["metadata"]})
        return sorted(scored, key=lambda x: -x["score"])[:k]

    def save(self) -> None:
        settings.paths().stores.mkdir(parents=True, exist_ok=True)
        settings.paths().vector.write_text(json.dumps({"docs": self.docs, "idf": self.idf, "vecs": self.vecs}, sort_keys=True))  # deterministic bytes (DVC)

    @classmethod
    def load(cls) -> "VectorStore":
        vs = cls()
        data = json.loads(settings.paths().vector.read_text())
        vs.docs, vs.idf, vs.vecs = data["docs"], data["idf"], data["vecs"]
        return vs
