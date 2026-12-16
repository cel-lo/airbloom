"""Pencarian potongan panduan: BM25 (kata kunci), embedding (makna), dan gabungan keduanya (RRF)."""
import hashlib
import math
import re
import zlib
from collections import Counter
from pathlib import Path
from typing import Callable

import numpy as np

from airbloom.rag.corpus import Chunk

STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "ini", "itu", "atau", "pada", "adalah", "akan", "juga",
    "agar", "supaya", "saya", "aku", "kamu", "apa", "apakah", "bagaimana", "gimana", "sebaiknya", "bisa", "harus",
    "sudah", "belum", "tidak", "nya", "ya", "tolong", "dong", "sih", "kah", "lah", "jika", "kalau", "kalo", "saja",
    "ada", "oleh", "karena", "seperti", "lebih", "sangat", "masih", "mau", "ingin", "boleh", "tanaman", "tanamanku",
}
_WORD = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in STOPWORDS]


def _pool(chunks: list[Chunk], plant_id: str | None) -> list[int]:
    """Jika tanaman diketahui, cari hanya di potongan tanaman itu dan potongan umum."""
    if plant_id is None:
        return list(range(len(chunks)))
    idx = [i for i, c in enumerate(chunks) if c.plant_id in (plant_id, None)]
    return idx if any(chunks[i].plant_id == plant_id for i in idx) else list(range(len(chunks)))


class BM25Retriever:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.docs = [Counter(tokenize(c.text)) for c in chunks]
        self.lens = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lens) / max(len(self.lens), 1)
        df = Counter(w for d in self.docs for w in d)
        n = len(chunks)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> np.ndarray:
        q = tokenize(query)
        out = np.zeros(len(self.chunks))
        for i, (d, length) in enumerate(zip(self.docs, self.lens)):
            for w in q:
                f = d.get(w, 0)
                if f:
                    out[i] += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
        return out

    def search(self, query: str, k: int = 5, plant_id: str | None = None) -> list[tuple[Chunk, float]]:
        s = self.scores(query)
        order = sorted(_pool(self.chunks, plant_id), key=lambda i: -s[i])[:k]
        return [(self.chunks[i], float(s[i])) for i in order]


class EmbeddingRetriever:
    def __init__(self, chunks: list[Chunk], embed: Callable[[list[str]], np.ndarray], cache_path: Path | None = None):
        self.chunks, self.embed = chunks, embed
        texts = [f"passage: {c.text}" for c in chunks]
        key = hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()
        if cache_path and Path(cache_path).is_file():
            try:
                cached = np.load(cache_path)
                if str(cached["key"]) == key:
                    self.vecs = cached["vecs"]
                    return
            except Exception:  # cache rusak/setengah tertulis: bangun ulang saja
                pass
        self.vecs = self._norm(np.asarray(embed(texts), dtype=np.float32))
        if cache_path:
            Path(cache_path).parent.mkdir(parents=True, exist_ok=True)
            np.savez(cache_path, key=key, vecs=self.vecs)

    @staticmethod
    def _norm(v: np.ndarray) -> np.ndarray:
        return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-12)

    def scores(self, query: str) -> np.ndarray:
        q = self._norm(np.asarray(self.embed([f"query: {query}"]), dtype=np.float32))[0]
        return self.vecs @ q

    def relative(self, query: str) -> np.ndarray:
        """Kosinus dikurangi median kosinus seluruh korpus. Kosinus e5 berdempetan (~0,75–0,92) untuk teks apa pun,
        jadi selisih terhadap median lebih jelas memisahkan pertanyaan yang benar-benar cocok."""
        s = self.scores(query)
        return s - np.median(s)

    def search(self, query: str, k: int = 5, plant_id: str | None = None) -> list[tuple[Chunk, float]]:
        s = self.relative(query)
        order = sorted(_pool(self.chunks, plant_id), key=lambda i: -s[i])[:k]
        return [(self.chunks[i], float(s[i])) for i in order]


class HybridRetriever:
    """Reciprocal Rank Fusion dari BM25 dan embedding; skor yang dilaporkan = skor relatif embedding."""

    def __init__(self, bm25: BM25Retriever, emb: EmbeddingRetriever, rrf_k: int = 60):
        self.bm25, self.emb, self.rrf_k = bm25, emb, rrf_k
        self.chunks = emb.chunks

    def search(self, query: str, k: int = 5, plant_id: str | None = None) -> list[tuple[Chunk, float]]:
        pool = _pool(self.chunks, plant_id)
        b, e = self.bm25.scores(query), self.emb.relative(query)
        fused = Counter()
        for s in (b, e):
            for rank, i in enumerate(sorted(pool, key=lambda i: -s[i])):
                fused[i] += 1 / (self.rrf_k + rank + 1)
        order = sorted(pool, key=lambda i: -fused[i])[:k]
        return [(self.chunks[i], float(e[i])) for i in order]


def e5_embedder(model_name: str = "intfloat/multilingual-e5-small") -> Callable[[list[str]], np.ndarray]:
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(model_name, device="cpu")
    return lambda texts: model.encode(texts, normalize_embeddings=True, batch_size=32)


def hash_embedder(dim: int = 512) -> Callable[[list[str]], np.ndarray]:
    """Kantong-kata ter-hash tanpa unduhan: untuk tes dan cadangan luring, bukan pengganti e5."""
    def embed(texts):
        out = np.zeros((len(texts), dim), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in tokenize(t.split(": ", 1)[-1] if t.startswith(("query: ", "passage: ")) else t):
                out[i, zlib.crc32(w.encode("utf-8")) % dim] += 1
        return out + 1e-6
    return embed
