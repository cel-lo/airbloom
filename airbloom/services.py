"""Memuat katalog, model cek foto, dan Master tanaman. Dipakai bersama oleh aplikasi Streamlit dan API."""
import json
import logging
import os
from pathlib import Path

from airbloom.catalog import Catalog, check_data
from airbloom.garden import GardenStore

ROOT = Path(__file__).resolve().parents[1]


def data_dir() -> Path:
    return Path(os.environ.get("AIRBLOOM_DATA_DIR", str(ROOT / "data")))


def user_dir() -> Path:
    return Path(os.environ.get("AIRBLOOM_USER_DIR", str(ROOT / "data" / "user")))


def load_catalog(data: Path) -> tuple[Catalog | None, list[str]]:
    problems = check_data(data)
    return (None if problems else Catalog.load(data)), problems


def get_store() -> GardenStore:
    return GardenStore(user_dir())


def load_disease_model(model_dir: Path, data: Path):
    """(model, None) atau (None, pesan untuk pengguna)."""
    from airbloom.disease import DiseaseModel, ModelNotReady
    from airbloom.disease_classes import load_classes
    try:
        return DiseaseModel.load(model_dir, load_classes(data)), None
    except (ModelNotReady, ImportError):
        return None, "Fitur cek foto belum siap di komputer ini."
    except ValueError as e:
        return None, f"Fitur cek foto belum siap: {e}"
    except Exception:  # file model rusak/setengah tertulis atau arsitektur tidak cocok
        return None, "Fitur cek foto belum siap: file model rusak. Latih ulang atau salin ulang modelnya."


def model_dir() -> Path:
    return Path(os.environ.get("AIRBLOOM_MODEL_DIR", str(ROOT / "models" / "disease")))


def load_retriever(data: Path, rag_dir: Path, embed_kind: str):
    """(retriever, ambang skor minimum) sesuai hasil evaluasi di reports/rag/metrics.json."""
    from airbloom.rag.corpus import build_corpus
    from airbloom.rag.llm import load_env
    from airbloom.rag.retrieval import BM25Retriever, EmbeddingRetriever, HybridRetriever, e5_embedder, hash_embedder
    chunks = build_corpus(data)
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
        emb = EmbeddingRetriever(chunks, embed, rag_dir / f"{embed_kind}_index.npz")
    except Exception:  # model makna belum terunduh/terpasang: tetap jalan dengan pencarian kata kunci
        logging.getLogger("airbloom").warning("Model makna tidak bisa dimuat; Tanya Master memakai BM25.",
                                              exc_info=True)
        # shortcut: hasil ini tersimpan di cache sampai server di-restart; restart setelah model diunduh
        return bm25, 1e-9  # skor BM25 0 = tidak ada kata yang cocok sama sekali → "belum punya sumber"
    method = metrics.get("best_method", "embedding")
    retriever = {"bm25": bm25, "embedding": emb, "hybrid": HybridRetriever(bm25, emb)}.get(method, emb)
    # tanpa hasil evaluasi: 0,06 (skor relatif; pertanyaan uji dalam cakupan semuanya ≥ ~0,065)
    return retriever, metrics.get("min_score", 0.06)


def rag_settings() -> tuple[Path, Path, str]:
    return (data_dir(), Path(os.environ.get("AIRBLOOM_RAG_DIR", str(ROOT / "models" / "rag"))),
            os.environ.get("AIRBLOOM_EMBED", "e5"))


def make_assistant(catalog: Catalog, retriever, min_score: float):
    """Master tanaman. Otak dipilih lewat AIRBLOOM_LLM di server (.env); pengguna tidak mengatur apa pun."""
    from airbloom.rag.assistant import Assistant
    from airbloom.rag.llm import get_llm_chain
    try:
        min_score = float(os.environ.get("AIRBLOOM_MIN_SCORE", min_score))
    except ValueError:
        pass
    return Assistant(retriever, get_llm_chain(), min_score, plants=catalog.plants)
