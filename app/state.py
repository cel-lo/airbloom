"""Akses bersama ke katalog dan Kebunku untuk semua halaman."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from airbloom.catalog import Catalog, check_data  # noqa: E402
from airbloom.garden import GardenStore  # noqa: E402


@st.cache_resource
def _load(data_dir: str) -> tuple[Catalog | None, list[str]]:
    problems = check_data(Path(data_dir))
    return (None if problems else Catalog.load(Path(data_dir))), problems


def get_catalog() -> Catalog:
    catalog, problems = _load(os.environ.get("AIRBLOOM_DATA_DIR", str(ROOT / "data")))
    if problems:
        st.error("Data tanaman bermasalah, perbaiki dulu sebelum aplikasi bisa dipakai:\n\n"
                 + "\n".join(f"- {p}" for p in problems))
        st.stop()
    return catalog


def get_store() -> GardenStore:
    return GardenStore(Path(os.environ.get("AIRBLOOM_USER_DIR", ROOT / "data" / "user")))


@st.cache_resource
def _load_model(model_dir: str, data_dir: str):
    from airbloom.disease import DiseaseModel, ModelNotReady
    from airbloom.disease_classes import load_classes
    try:
        return DiseaseModel.load(Path(model_dir), load_classes(Path(data_dir))), None
    except (ModelNotReady, ImportError):
        return None, "Fitur cek foto belum siap di komputer ini."
    except ValueError as e:
        return None, f"Fitur cek foto belum siap: {e}"
    except Exception:  # file model rusak/setengah tertulis atau arsitektur tidak cocok
        return None, "Fitur cek foto belum siap: file model rusak. Latih ulang atau salin ulang modelnya."


def get_disease_model():
    """(model, None) atau (None, pesan untuk pengguna)."""
    return _load_model(os.environ.get("AIRBLOOM_MODEL_DIR", str(ROOT / "models" / "disease")),
                       os.environ.get("AIRBLOOM_DATA_DIR", str(ROOT / "data")))


@st.cache_resource
def _load_retriever(data_dir: str, rag_dir: str, embed_kind: str):
    import json

    from airbloom.rag.corpus import build_corpus
    from airbloom.rag.llm import load_env
    from airbloom.rag.retrieval import BM25Retriever, EmbeddingRetriever, HybridRetriever, e5_embedder, hash_embedder
    chunks = build_corpus(Path(data_dir))
    bm25 = BM25Retriever(chunks)
    metrics_path = ROOT / "reports" / "rag" / "metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.is_file() else {}
    if metrics.get("embed") != embed_kind:  # ambang hasil evaluasi hanya berlaku untuk embedder yang dievaluasi
        metrics = {}
    try:
        if embed_kind == "hash":
            embed = hash_embedder()
        else:
            hf_home = load_env().get("HF_HOME")  # lokasi cache model makna boleh diatur di .env
            if hf_home:
                os.environ.setdefault("HF_HOME", hf_home)
            # jangan mengunduh 470 MB diam-diam di tengah chat; unduh lewat scripts/eval_rag.py
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            embed = e5_embedder()
        emb = EmbeddingRetriever(chunks, embed, Path(rag_dir) / f"{embed_kind}_index.npz")
    except Exception:  # model makna belum terunduh/terpasang: tetap jalan dengan pencarian kata kunci
        import logging
        logging.getLogger("airbloom").warning("Model makna tidak bisa dimuat; Tanya Master memakai BM25.",
                                              exc_info=True)
        # shortcut: hasil ini tersimpan di cache sampai server di-restart; restart setelah model diunduh
        return bm25, 1e-9  # skor BM25 0 = tidak ada kata yang cocok sama sekali → "belum punya sumber"
    method = metrics.get("best_method", "embedding")
    retriever = {"bm25": bm25, "embedding": emb, "hybrid": HybridRetriever(bm25, emb)}.get(method, emb)
    # tanpa hasil evaluasi: 0,06 (skor relatif; pertanyaan uji dalam cakupan semuanya ≥ ~0,065)
    return retriever, metrics.get("min_score", 0.06)


def get_assistant():
    """Master tanaman. Otak dipilih lewat AIRBLOOM_LLM di server (.env); pengguna tidak mengatur apa pun."""
    from airbloom.rag.assistant import Assistant
    from airbloom.rag.llm import get_llm_chain
    catalog = get_catalog()
    retriever, min_score = _load_retriever(os.environ.get("AIRBLOOM_DATA_DIR", str(ROOT / "data")),
                                           os.environ.get("AIRBLOOM_RAG_DIR", str(ROOT / "models" / "rag")),
                                           os.environ.get("AIRBLOOM_EMBED", "e5"))
    try:
        min_score = float(os.environ.get("AIRBLOOM_MIN_SCORE", min_score))
    except ValueError:
        pass
    return Assistant(retriever, get_llm_chain(), min_score, plants=catalog.plants)
