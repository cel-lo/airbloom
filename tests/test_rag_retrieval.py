import numpy as np

from airbloom.rag.corpus import Chunk
from airbloom.rag.retrieval import BM25Retriever, EmbeddingRetriever, HybridRetriever, tokenize

VOCAB = ["siram", "pagi", "pupuk", "kompos", "daun", "kuning", "bercak", "tomat", "cabai", "akar", "busuk"]


def fake_embed(texts):
    """Bag-of-words di atas VOCAB, cukup untuk menguji urutan tanpa model sungguhan."""
    out = np.array([[t.lower().count(w) for w in VOCAB] for t in texts], dtype=float)
    return out + 1e-6


def ch(cid, plant, text):
    return Chunk(cid, plant, cid, text, ())


CHUNKS = [
    ch("guide:cabai:Menyiram", "cabai", "Cabai — Menyiram: siram pagi atau sore, jangan tergenang."),
    ch("guide:cabai:Masalah umum", "cabai", "Cabai — Masalah umum: daun kuning karena kurang pupuk."),
    ch("guide:tomat:Masalah umum", "tomat", "Tomat — Masalah umum: daun menguning dan bercak, busuk akar."),
    ch("guide:tomat:Memupuk", "tomat", "Tomat — Memupuk: pupuk kompos tiap dua minggu."),
]


def test_tokenize_drops_stopwords_and_punctuation():
    assert tokenize("Kapan, sebaiknya, CABAI disiram yang benar?") == ["kapan", "cabai", "disiram", "benar"]


def test_bm25_finds_exact_terms():
    top = BM25Retriever(CHUNKS).search("pupuk kompos", k=2)
    assert top[0][0].id == "guide:tomat:Memupuk"
    assert len(top) == 2 and top[0][1] >= top[1][1]


def test_embedding_cache_rebuilt_when_corpus_changes(tmp_path):
    calls = []

    def counting(texts):
        calls.append(len(texts))
        return fake_embed(texts)

    cache = tmp_path / "idx.npz"
    EmbeddingRetriever(CHUNKS, counting, cache)
    EmbeddingRetriever(CHUNKS, counting, cache)
    assert calls == [4]  # kedua kali dibaca dari cache
    EmbeddingRetriever(CHUNKS[:3], counting, cache)
    assert calls == [4, 3]


def test_embedding_scores_are_bounded():
    top = EmbeddingRetriever(CHUNKS, fake_embed).search("siram pagi", k=1)
    assert top[0][0].id == "guide:cabai:Menyiram"
    assert 0.5 < top[0][1] <= 1.0001  # kosinus: cocok sebagian, tidak pernah lebih dari 1


def test_hybrid_combines_rankings():
    emb = EmbeddingRetriever(CHUNKS, fake_embed)
    top = HybridRetriever(BM25Retriever(CHUNKS), emb).search("pupuk kompos", k=3)
    assert top[0][0].id == "guide:tomat:Memupuk"
    # skor hybrid yang dilaporkan = kosinus embedding potongan itu
    assert top[0][1] == emb.search("pupuk kompos", k=1)[0][1]


def test_plant_boost_prefers_user_plant():
    for r in (BM25Retriever(CHUNKS), EmbeddingRetriever(CHUNKS, fake_embed)):
        assert r.search("daun kuning", k=1)[0][0].plant_id == "cabai"
        assert r.search("daun kuning", k=1, plant_id="tomat")[0][0].plant_id == "tomat"


def test_hash_embedder_is_deterministic_and_word_based():
    from airbloom.rag.retrieval import hash_embedder
    e = hash_embedder()
    v = e(["siram pagi", "siram pagi", "pupuk kompos"])
    assert v.shape[0] == 3 and (v[0] == v[1]).all() and not (v[0] == v[2]).all()
    top = EmbeddingRetriever(CHUNKS, e).search("pupuk kompos", k=1)
    assert top[0][0].id == "guide:tomat:Memupuk"


def test_embedding_score_is_relative_to_median():
    r = EmbeddingRetriever(CHUNKS, fake_embed)
    cos = r.scores("siram pagi")
    top = r.search("siram pagi", k=1)[0][1]
    assert abs(top - (cos.max() - np.median(cos))) < 1e-6


def test_corrupt_cache_is_rebuilt(tmp_path):
    cache = tmp_path / "idx.npz"
    cache.write_bytes(b"bukan npz")
    r = EmbeddingRetriever(CHUNKS, fake_embed, cache)
    assert r.search("pupuk kompos", k=1)[0][0].id == "guide:tomat:Memupuk"
