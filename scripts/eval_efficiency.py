"""Efisiensi per fitur di laptop demo: waktu muat, waktu satu panggilan, dan memori puncak.

Setiap fitur diukur di proses Python sendiri supaya memorinya tidak tercampur. Otak Ollama berjalan di proses
Ollama, jadi memorinya dibaca dari API /api/ps setelah satu pertanyaan kecil.
Jalankan: python scripts/eval_efficiency.py  → reports/efficiency/
"""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FEATURES = {"rekomendasi": "Saran Tanaman (kata kunci + peringkat)",
            "penyakit": "Cek Foto (EfficientNet-B0, CPU)",
            "pencarian": "Tanya Master: pencarian panduan (e5-small)"}
SAMPLE_STORY = "balkon kos panas kena matahari langsung, sering pergi, pengen sayur"


def peak_mb() -> float:
    """Memori puncak (working set / max RSS) proses ini dalam MB."""
    if sys.platform == "win32":
        class PMC(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                               "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                               "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")]
        c = PMC(); c.cb = ctypes.sizeof(PMC)
        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        ctypes.WinDLL("psapi").GetProcessMemoryInfo(ctypes.c_void_p(k32.GetCurrentProcess()), ctypes.byref(c), c.cb)
        return c.PeakWorkingSetSize / 2**20
    import resource
    kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return kb / 2**20 if sys.platform == "darwin" else kb / 1024  # macOS: byte, Linux: KB


def ollama_usage(ps: dict) -> list[dict]:
    return [{"name": m["name"], "size_mb": round(m["size"] / 2**20, 0),
             "gpu_share": round(m.get("size_vram", 0) / m["size"], 2) if m["size"] else 0.0}
            for m in ps.get("models", [])]


def _child(feature: str) -> dict:
    t0 = time.perf_counter()
    if feature == "rekomendasi":
        from airbloom.catalog import Catalog
        from airbloom.rec.criteria import keyword_criteria
        from airbloom.rec.rank import recommend
        plants = Catalog.load(ROOT / "data").plants
        call = lambda: recommend(plants, keyword_criteria(SAMPLE_STORY))  # noqa: E731
    elif feature == "penyakit":
        import numpy as np
        from PIL import Image

        from airbloom.disease import DiseaseModel
        from airbloom.disease_classes import load_classes
        model = DiseaseModel.load(ROOT / "models" / "disease", load_classes(ROOT / "data"))
        img = Image.fromarray(np.random.default_rng(0).integers(0, 255, (512, 512, 3), dtype=np.uint8))
        call = lambda: model.diagnose(img, "cabai")  # noqa: E731
    elif feature == "pencarian":
        os.environ.setdefault("HF_HUB_OFFLINE", "1")  # model makna harus sudah terunduh lewat eval_rag.py
        from airbloom.rag.corpus import build_corpus
        from airbloom.rag.retrieval import EmbeddingRetriever, e5_embedder
        r = EmbeddingRetriever(build_corpus(ROOT / "data"), e5_embedder(), ROOT / "models" / "rag" / "e5_index.npz")
        call = lambda: r.search("kenapa daun cabai keriting?", k=4)  # noqa: E731
    else:
        raise SystemExit(f"fitur tidak dikenal: {feature}")
    call()  # panggilan pertama ikut dihitung sebagai muat (pemanasan)
    load_s = time.perf_counter() - t0
    times = []
    for _ in range(20):
        t = time.perf_counter(); call(); times.append((time.perf_counter() - t) * 1000)
    return {"load_s": round(load_s, 2), "call_ms": round(sorted(times)[len(times) // 2], 2),
            "peak_mb": round(peak_mb(), 0)}


def _ollama(model: str, url: str = "http://localhost:11434") -> list[dict]:
    try:
        from airbloom.rag.llm import OllamaLLM
        OllamaLLM(model=model, url=url).generate("Jawab singkat.", "Halo")
        with urllib.request.urlopen(f"{url}/api/ps", timeout=10) as resp:
            return ollama_usage(json.load(resp))
    except Exception as e:  # Ollama mati: laporkan, jangan gagal total
        print("Ollama tidak bisa diukur:", e)
        return []


def write_summary(m: dict, out: Path):
    L = ["# Ringkasan efisiensi", "",
         "Dihasilkan otomatis oleh `scripts/eval_efficiency.py`. Laptop demo: RAM 16 GB, RTX 3050 Laptop 6 GB. "
         f"Fitur Python diukur di {m['device']}, masing-masing di prosesnya sendiri.", "",
         "| Fitur | Waktu muat (s) | Satu panggilan, median (ms) | Memori puncak proses (MB) |", "|---|---|---|---|"]
    for k, v in m["features"].items():
        L.append(f"| {FEATURES.get(k, k)} | {v['load_s']} | {v['call_ms']} | {v['peak_mb']:.0f} |")
    L += ["", "Waktu muat termasuk impor pustaka dan panggilan pertama. Memori puncak termasuk Python dan pustakanya.",
          "", "## Otak LLM (proses Ollama)", ""]
    if m["ollama"]:
        L += ["| Model | Memori terpakai (MB) | Di GPU |", "|---|---|---|"]
        L += [f"| {o['name']} | {o['size_mb']:.0f} | {o['gpu_share']:.0%} |" for o in m["ollama"]]
        L += ["", "Waktu jawab otak ada di `reports/rag/RINGKASAN.md` dan `reports/rec/RINGKASAN.md`."]
    else:
        L.append("Ollama tidak berjalan saat pengukuran.")
    out.mkdir(parents=True, exist_ok=True)
    (out / "RINGKASAN.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--child")
    ap.add_argument("--out", type=Path, default=ROOT / "reports" / "efficiency")
    ap.add_argument("--ollama-model", default="qwen2.5:7b")
    a = ap.parse_args()
    if a.child:
        print(json.dumps(_child(a.child)))
        return
    feats = {}
    for f in FEATURES:
        r = subprocess.run([sys.executable, __file__, "--child", f], capture_output=True, text=True, cwd=ROOT)
        if r.returncode != 0:
            print(f"{f} gagal:\n{r.stderr[-800:]}")
            continue
        feats[f] = json.loads(r.stdout.strip().splitlines()[-1])
        print(f, feats[f])
    m = {"device": "cpu", "features": feats, "ollama": _ollama(a.ollama_model)}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "metrics.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
    write_summary(m, a.out)


if __name__ == "__main__":
    main()
