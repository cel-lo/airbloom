"""Bandingkan varian model penyakit (reports/disease/variants/<v>/) dan pilih model untuk aplikasi.

Aturan memilih: macro-F1 (dengan info tanaman) tertinggi di pd_cal, asalkan akurasi pv_test tidak turun lebih dari
5 poin dari v0. Batas awalnya 2 poin; diubah setelah hasil pertama terlihat (lihat REVISI). pd_test hanya dilaporkan.
Pakai:  python scripts/compare_disease.py   → reports/disease/VARIAN.md, varian.png; cetak nama varian terpilih.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_PV_DROP = 0.05
REVISI = ("Batas awal penurunan foto lab adalah 2 poin dan ambang dipilih dengan aturan \"benar dikurangi salah\". "
          "Keduanya diubah setelah melihat hasil pertama: v2 turun 2,8 poin di foto lab dan ambang lamanya menerima "
          "semua foto. Pemilik proyek memutuskan memakai v2 karena pengguna memotret di lapangan, bukan di lab. "
          "Ambang kini dipilih di pd_cal sebagai ambang terkecil yang membuat jawaban minimal 80% benar.")
GREEN, GREY, INK = "#1E9E55", "#A7B3AC", "#12301F"


def load(variants_dir: Path) -> dict:
    out = {}
    for d in sorted(p for p in variants_dir.iterdir() if (p / "metrics.json").is_file()):
        out[d.name] = {"metrics": json.loads((d / "metrics.json").read_text(encoding="utf-8")),
                       "meta": json.loads((d / "model_meta.json").read_text(encoding="utf-8"))}
    return out


def choose(vs: dict) -> str:
    base = vs["v0"]["metrics"]["pv_test"]["masked"]["accuracy"]
    ok = {k: v for k, v in vs.items() if base - v["metrics"]["pv_test"]["masked"]["accuracy"] <= MAX_PV_DROP}
    return max(sorted(ok), key=lambda k: ok[k]["metrics"]["calib"]["masked"]["macro_f1"])


def pct(x):
    return f"{x:.1%}".replace(".0%", "%")


def write(variants_dir: Path, out: Path) -> str:
    vs = load(variants_dir)
    chosen = choose(vs)
    L = ["# Varian model penyakit daun", "",
         "Dihasilkan otomatis oleh `scripts/compare_disease.py`. Semua varian memakai EfficientNet-B0 dari bobot "
         "ImageNet. Ambangnya dipilih di `pd_cal` (25% PlantDoc train yang tidak ikut dilatih), lalu diuji di "
         "`pv_test` dan `pd_test` yang sama. Foto PlantDoc train yang mirip foto uji sudah dibuang "
         "(`plantdoc_split.json`).", "",
         f"**Aturan memilih:** macro-F1 tertinggi di `pd_cal`, dengan syarat akurasi foto lab tidak turun lebih dari "
         f"{MAX_PV_DROP * 100:.0f} poin dari v0. Terpilih: **{chosen}**.", "",
         f"**Catatan jujur:** aturan ini direvisi setelah melihat hasil pertama. {REVISI}", "",
         "| Varian | Data latih | Augmentasi | Epoch dipilih dengan | Macro-F1 pd_cal | Akurasi foto lab | "
         "Akurasi foto lapangan | Macro-F1 foto lapangan | Foto lapangan dijawab | Akurasi yang dijawab |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in vs.items():
        m, meta = v["metrics"], v["meta"]
        name = f"**{k}**" if k == chosen else k
        L.append(f"| {name} | {meta['trained_on']} | {meta.get('aug', 'standard')} | "
                 f"{meta.get('selected_on', 'pv_val')} | {m['calib']['masked']['macro_f1']:.2f} | "
                 f"{pct(m['pv_test']['masked']['accuracy'])} | {pct(m['pd_test']['masked']['accuracy'])} | "
                 f"{m['pd_test']['masked']['macro_f1']:.2f} | {pct(m['rejection']['pd_test_coverage'])} | "
                 f"{pct(m['rejection']['pd_test_accuracy_accepted']) if m['rejection']['pd_test_coverage'] else '–'} |")
    n_pd = next(iter(vs.values()))["metrics"]["pd_test"]["n"]
    L += ["", f"Foto lapangan = PlantDoc test, n={n_pd}. Sampelnya kecil, jadi selisih beberapa poin belum tentu "
          "bermakna. Semua akurasi memakai info jenis tanaman dari Kebunku.", "", "![Varian](varian.png)", ""]
    out.mkdir(parents=True, exist_ok=True)
    (out / "VARIAN.md").write_text("\n".join(L), encoding="utf-8")

    fig, ax = plt.subplots(figsize=(8, 3.6))
    names = list(vs)
    w = 0.38
    for j, (split, label, color) in enumerate((("pv_test", "Foto lab", GREY), ("pd_test", "Foto lapangan", GREEN))):
        vals = [vs[k]["metrics"][split]["masked"]["accuracy"] for k in names]
        xs = [i + (j - 0.5) * w for i in range(len(names))]
        ax.bar(xs, vals, w * 0.92, color=color, label=label)
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.015, pct(v), ha="center", fontsize=9, color=INK)
    ax.set_xticks(range(len(names)), [f"{k} (terpilih)" if k == chosen else k for k in names])
    ax.set_ylim(0, 1.25)  # ruang untuk legenda di atas label batang
    ax.set_yticks([0, .2, .4, .6, .8, 1])
    ax.set_ylabel("Akurasi")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper right", ncols=2)
    ax.set_title("Akurasi per varian model (dengan info jenis tanaman)", loc="left", fontsize=11, color=INK)
    fig.tight_layout()
    fig.savefig(out / "varian.png", dpi=150)
    plt.close(fig)
    return chosen


if __name__ == "__main__":
    print(write(ROOT / "reports/disease/variants", ROOT / "reports/disease"))
    sys.exit(0)
