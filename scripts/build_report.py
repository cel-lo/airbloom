"""Ringkasan angka untuk laporan: membaca reports/*/metrics.json, menulis reports/LAPORAN_ANGKA.md
dan reports/grafik_gabungan.png. Tidak ada angka yang diketik tangan; jalankan ulang setelah evaluasi diulang.
Jalankan: python scripts/build_report.py
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COMPONENTS = {"disease": "Deteksi penyakit", "rag": "Master tanaman", "rec": "Rekomendasi", "efficiency": "Efisiensi"}
GREEN, GREY, INK = "#1E9E55", "#A7B3AC", "#12301F"


def collect(reports: Path) -> dict:
    out = {}
    for comp in COMPONENTS:
        f = reports / comp / "metrics.json"
        out[comp] = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    return out


def pct(x: float) -> str:
    return f"{x:.1%}".replace(".0%", "%")


def rows(m: dict) -> list[tuple[str, str, str, str]]:
    """(komponen, metrik, nilai, keterangan)."""
    R = []
    d = m.get("disease")
    if d:
        pv, pd = d["pv_test"], d["pd_test"]
        R += [("Deteksi penyakit", "Akurasi foto lab (PlantVillage test)", pct(pv["masked"]["accuracy"]),
               f"n={pv['n']}, macro-F1 {pv['masked']['macro_f1']:.2f}"),
              ("Deteksi penyakit", "Akurasi foto lapangan (PlantDoc test)", pct(pd["masked"]["accuracy"]),
               f"n={pd['n']}, macro-F1 {pd['masked']['macro_f1']:.2f}; uji silang, data tidak dipakai melatih"),
              ("Deteksi penyakit", "Foto lapangan yang berani dijawab", pct(d["rejection"]["pd_test_coverage"]),
               f"akurasi pada yang dijawab {pct(d['rejection']['pd_test_accuracy_accepted'])}; sisanya \"belum yakin\""),
              ("Deteksi penyakit", "Waktu per foto (CPU, median)", f"{d['latency_ms']['median']:.0f} ms",
               f"ukuran model {d['model_size_mb']:.1f} MB")]
    else:
        R.append(("Deteksi penyakit", "—", "belum ada hasil evaluasi", "jalankan scripts/eval_disease.py"))
    g = m.get("rag")
    if g:
        best = g["best_method"]
        b = g["retrieval"][best]
        R.append(("Master tanaman", f"Retrieval hit@3 ({best})", pct(b["hit@3"]),
                  f"MRR {b['mrr']:.2f}; {g['n_questions']} pertanyaan uji"))
        for name, a in g.get("answers", {}).items():
            R.append(("Master tanaman", f"Jawaban menyebut sumber ({name})", pct(a["cites_source"]),
                      f"median {a['latency_median']:.1f} s per jawaban"))
    else:
        R.append(("Master tanaman", "—", "belum ada hasil evaluasi", "jalankan scripts/eval_rag.py"))
    r = m.get("rec")
    if r:
        for name, e in r["extraction"].items():
            R.append(("Rekomendasi", f"Ketepatan membaca cerita ({name})", pct(e["mean"]),
                      f"rata-rata 6 field, {r['n_descriptions']} deskripsi"))
        h, base, w = r["ranking"]["hybrid"], r["ranking"]["baseline"], r["ranking"]["hybrid_vs_baseline"]
        R += [("Rekomendasi", "NDCG@5 hybrid vs baseline", f"{h['ndcg@5']:.2f} vs {base['ndcg@5']:.2f}",
               f"P@5 {h['p@5']:.2f} vs {base['p@5']:.2f}"),
              ("Rekomendasi", "Menang/seri/kalah vs baseline", f"{w['menang']}/{w['seri']}/{w['kalah']}",
               "per skenario, NDCG@5")]
    else:
        R.append(("Rekomendasi", "—", "belum ada hasil evaluasi", "jalankan scripts/eval_rec.py"))
    e = m.get("efficiency")
    if e:
        for name, f in e["features"].items():
            R.append(("Efisiensi", f"Memori puncak: {name}", f"{f['peak_mb']:.0f} MB",
                      f"muat {f['load_s']} s, satu panggilan {f['call_ms']} ms"))
        for o in e.get("ollama", []):
            R.append(("Efisiensi", f"Memori otak {o['name']}", f"{o['size_mb']:.0f} MB",
                      f"{pct(o['gpu_share'])} di GPU"))
    else:
        R.append(("Efisiensi", "—", "belum ada hasil evaluasi", "jalankan scripts/eval_efficiency.py"))
    return R


def _bars(ax, labels, values, colors, fmt, title, xmax=None):
    y = range(len(labels))
    ax.barh(list(y), values, color=colors, height=0.55)
    ax.set_yticks(list(y), labels, fontsize=9)
    ax.invert_yaxis()
    top = xmax or max(values) * 1.25
    ax.set_xlim(0, top)
    for i, v in enumerate(values):
        ax.text(v + top * 0.01, i, fmt(v), va="center", fontsize=9, color=INK)
    ax.set_title(title, fontsize=11, loc="left", color=INK)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", labelsize=8)


def plot(m: dict, path: Path):
    fig, axes = plt.subplots(2, 2, figsize=(12, 7.5))
    (a, b), (c, d) = axes
    for ax in axes.flat:
        ax.axis("off")
    if m.get("disease"):
        a.axis("on")
        dm = m["disease"]
        _bars(a, ["Foto lab (PlantVillage)", "Foto lapangan (PlantDoc)", "Lapangan, yang dijawab saja"],
              [dm["pv_test"]["masked"]["accuracy"], dm["pd_test"]["masked"]["accuracy"],
               dm["rejection"]["pd_test_accuracy_accepted"]],
              [GREEN, GREY, GREY], pct, "Deteksi penyakit: akurasi", 1.15)
    if m.get("rag"):
        b.axis("on")
        ret = m["rag"]["retrieval"]
        _bars(b, [f"{k}" for k in ret], [v["hit@3"] for v in ret.values()],
              [GREEN if k == m["rag"]["best_method"] else GREY for k in ret], pct,
              "Master tanaman: hit@3 pencarian panduan", 1.15)
    if m.get("rec"):
        c.axis("on")
        rk = m["rec"]["ranking"]
        _bars(c, ["Hybrid NDCG@5", "Baseline NDCG@5", "Hybrid P@5", "Baseline P@5"],
              [rk["hybrid"]["ndcg@5"], rk["baseline"]["ndcg@5"], rk["hybrid"]["p@5"], rk["baseline"]["p@5"]],
              [GREEN, GREY, GREEN, GREY], lambda v: f"{v:.2f}", "Rekomendasi: hybrid vs baseline", 1.0)
    if m.get("efficiency"):
        d.axis("on")
        e = m["efficiency"]
        labels = [f"{k}" for k in e["features"]] + [o["name"] for o in e.get("ollama", [])]
        vals = [f["peak_mb"] for f in e["features"].values()] + [o["size_mb"] for o in e.get("ollama", [])]
        _bars(d, labels, vals, [GREEN] * len(e["features"]) + [GREY] * len(e.get("ollama", [])),
              lambda v: f"{v:.0f} MB", "Efisiensi: memori puncak per fitur")
    fig.suptitle("AirBloom: ringkasan evaluasi (evaluasi internal)", fontsize=13, color=INK, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def build(reports: Path):
    m = collect(reports)
    L = ["# Ringkasan angka untuk laporan", "",
         "Dihasilkan otomatis oleh `scripts/build_report.py` dari `reports/*/metrics.json`. Jangan diedit tangan.",
         "Label dan penilaian disusun oleh tim yang sama dengan pembuat sistem, jadi semua angka ini adalah "
         "**evaluasi internal**. Rincian dan batasan tiap komponen ada di `reports/<komponen>/RINGKASAN.md`.", "",
         "| Komponen | Metrik | Nilai | Keterangan |", "|---|---|---|---|"]
    L += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rows(m)]
    L += ["", "![Grafik gabungan](grafik_gabungan.png)", ""]
    (reports / "LAPORAN_ANGKA.md").write_text("\n".join(L), encoding="utf-8")
    plot(m, reports / "grafik_gabungan.png")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "reports")
