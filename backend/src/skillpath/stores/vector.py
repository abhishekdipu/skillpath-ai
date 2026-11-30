"""Vector / document store for JDs, rubrics, module descriptions, PoC guides and KT docs.

Two interchangeable backends behind one interface (add / build / save / search / load):

* `VectorStore`  - dependency-free TF-IDF + cosine, persisted as JSON. Deterministic, always built; it is the
                   DVC-tracked index and the fallback.
* `ChromaStore`  - ChromaDB persistent collection with dense sentence embeddings (all-MiniLM-L6-v2, ONNX).
                   Enabled with SKILLPATH_VECTOR=chroma and the `vector` extra (`uv sync --extra vector`).

`open_store()` returns the configured backend, falling back to TF-IDF if Chroma or its model is unavailable.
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


# ---------------------------------------------------------------------------------------------- dense backend
CHROMA_COLLECTION = "skillpath_docs"


def configured_backend() -> str:
    import os
    return os.environ.get("SKILLPATH_VECTOR", "tfidf").lower()


class ChromaStore:
    """ChromaDB-backed store with the same interface as VectorStore. Metadata values of None are stored as ""."""

    def __init__(self, embedding_function=None):
        import chromadb
        from chromadb.utils import embedding_functions

        self._client = chromadb.PersistentClient(path=str(settings.paths().stores / "chroma"))
        self._ef = embedding_function or embedding_functions.DefaultEmbeddingFunction()  # all-MiniLM-L6-v2 (ONNX)
        self._pending: list[tuple[str, str, dict]] = []

    def _collection(self, reset: bool = False):
        if reset:
            try:
                self._client.delete_collection(CHROMA_COLLECTION)
            except Exception:
                pass
        return self._client.get_or_create_collection(CHROMA_COLLECTION, metadata={"hnsw:space": "cosine"},
                                                     embedding_function=self._ef)

    def add(self, doc_id: str, text: str, metadata: dict) -> None:
        self._pending.append((doc_id, text, {k: ("" if v is None else str(v)) for k, v in metadata.items()}))

    def build(self) -> None:
        col = self._collection(reset=True)
        if self._pending:
            ids, docs, metas = zip(*self._pending)
            col.upsert(ids=list(ids), documents=list(docs), metadatas=list(metas))

    def save(self) -> None:  # persistent client writes on upsert
        pass

    @property
    def docs(self) -> list:
        return self._pending

    def search(self, query: str, k: int = 3, where: dict | None = None) -> list[dict]:
        col = self._collection()
        n = col.count()
        if not n:
            return []
        res = col.query(query_texts=[query], n_results=min(k, n), where=where or None)
        out = []
        for doc_id, dist, meta in zip(res["ids"][0], res["distances"][0], res["metadatas"][0]):
            out.append({"doc_id": doc_id, "score": round(1 - float(dist), 4),
                        "metadata": {mk: (mv or None) for mk, mv in (meta or {}).items()}})
        return out

    @classmethod
    def load(cls) -> "ChromaStore":
        return cls()


def open_store():
    """The configured search backend (SKILLPATH_VECTOR=chroma|tfidf), falling back to TF-IDF."""
    if configured_backend() == "chroma":
        try:
            return ChromaStore.load()
        except Exception as exc:  # chromadb not installed / model unavailable
            from skillpath.core import log
            log.event("vector_store", "chroma unavailable - falling back to TF-IDF", level="WARN", error=str(exc))
    return VectorStore.load()
