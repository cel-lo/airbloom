"""Evaluasi model penyakit daun: ambang penolakan (PlantDoc kalibrasi), uji PV dan PlantDoc, OOD, latensi.

Pakai:  python scripts/eval_disease.py --data D:\\airbloom-data\\disease
Semua angka dan grafik di reports/disease/ dihasilkan ulang oleh skrip ini.
"""
import argparse
import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from airbloom.disease import DiseaseModel, score  # noqa: E402
from airbloom.disease_classes import load_classes  # noqa: E402
from airbloom.metrics import (accuracy, choose_threshold_precision, confusion, coverage_curve,  # noqa: E402
                              macro_f1, per_class_prf)
from airbloom.vision import ImageListDataset, batches, eval_transform, flat_items, folder_items  # noqa: E402

THRESHOLDS = [round(i / 100, 2) for i in range(100)]
TARGET_PRECISION = 0.8  # foto yang dijawab harus minimal 80% benar di data kalibrasi
# Palet dataviz (mode terang, gambar statis): ramp biru untuk magnitudo, slot kategori 1-2 untuk seri.
BLUE_RAMP = ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
SERIES = ["#257de0", "#f47230"]
TEXT, TEXT2 = "#191919", "#666666"


def logits_for(model, items, device, batch=64):
    if not items:
        return np.zeros((0, len(model.classes))), np.zeros(0, dtype=int)
    dl = batches(ImageListDataset(items, eval_transform()), batch, False, 8)
    net = model.model.to(device)
    out = []
    with torch.no_grad():
        for x, _ in dl:
            out.append(net(x.to(device)).float().cpu().numpy())
    net.to("cpu")
    return np.concatenate(out), np.array([y for _, y in items])


def masked_pred(model, logits, plant_ids):
    """Prediksi dan keyakinan persis seperti aplikasi (airbloom.disease.score)."""
    out = [score(row, model.allowed(pid)) for row, pid in zip(logits, plant_ids)]
    return np.array([p for p, _ in out], dtype=int), np.array([c for _, c in out])


def summarize(model, logits, y):
    n = len(model.classes)
    present = sorted(set(y.tolist()))
    plants = [model.classes[i].plant_id for i in y]
    mpred, mconf = masked_pred(model, logits, plants)
    cm_u, cm_m = confusion(y, logits.argmax(1), n), confusion(y, mpred, n)
    res = {"n": int(len(y)), "classes_present": len(present),
           "unmasked": {"accuracy": accuracy(cm_u), "macro_f1": macro_f1(cm_u, present)},
           "masked": {"accuracy": accuracy(cm_m), "macro_f1": macro_f1(cm_m, present)}}
    return res, cm_m, mpred, mconf, present


def round_all(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, dict):
        return {k: round_all(v) for k, v in x.items()}
    return x


def plot_confusion(cm, ids, present, title, path):
    rows = cm[present].astype(float)
    norm = rows / rows.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(11, 0.42 * len(present) + 2.2))
    ax.imshow(norm, cmap=LinearSegmentedColormap.from_list("biru", BLUE_RAMP), vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(ids)), ids, rotation=60, ha="right", fontsize=7, color=TEXT2)
    ax.set_yticks(range(len(present)), [ids[i] for i in present], fontsize=7, color=TEXT2)
    for r, i in enumerate(present):  # angka = persen benar (sel diagonal) tiap baris
        ax.text(i, r, f"{norm[r, i]:.0%}", ha="center", va="center", fontsize=6,
                color="white" if norm[r, i] > 0.5 else TEXT)
    ax.set_xlabel("Prediksi", color=TEXT)
    ax.set_ylabel("Label sebenarnya", color=TEXT)
    ax.set_title(title + "\nAngka = persen foto yang ditebak benar; warna = sebaran tebakan per baris",
                 loc="left", color=TEXT, fontsize=10)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def plot_coverage(curve, t, path):
    ts = [c[0] for c in curve]
    fig, ax = plt.subplots(figsize=(7, 4.6))
    for k, (label, color) in enumerate((("Foto yang dijawab (coverage)", SERIES[0]),
                                        ("Akurasi pada foto yang dijawab", SERIES[1])), start=1):
        # akurasi tidak terdefinisi kalau tidak ada foto yang dijawab: jangan digambar sebagai 0
        ys = [c[k] if k == 1 or c[1] > 0 else np.nan for c in curve]
        ax.plot(ts, ys, color=color, linewidth=2, label=label)
    ax.axvline(t, color=TEXT2, linewidth=1, linestyle="--")
    ax.text(t + 0.01, 0.03, f"ambang terpilih = {t:.2f}", color=TEXT2, fontsize=8)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("Ambang keyakinan", color=TEXT)
    ax.set_title("PlantDoc (foto lapangan): makin tinggi ambang, makin sedikit foto dijawab",
                 loc="left", color=TEXT, fontsize=10)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def plot_pv_vs_pd(m, path):
    groups = ["Akurasi\nPlantVillage", "Akurasi\nPlantDoc", "Macro-F1\nPlantVillage", "Macro-F1\nPlantDoc"]
    keys = [("pv_test", "accuracy"), ("pd_test", "accuracy"), ("pv_test", "macro_f1"), ("pd_test", "macro_f1")]
    x = np.arange(len(groups))
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for k, (mode, label) in enumerate((("unmasked", "Tanpa info jenis tanaman"),
                                       ("masked", "Dengan info jenis tanaman (dipakai aplikasi)"))):
        vals = [m[s][mode][metric] for s, metric in keys]
        bars = ax.bar(x + (k - 0.5) * 0.38, vals, 0.36, color=SERIES[k], label=label)
        ax.bar_label(bars, [f"{v:.0%}" for v in vals], fontsize=8, color=TEXT, padding=2)
    ax.set_xticks(x, groups, fontsize=9, color=TEXT)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0], ["0%", "25%", "50%", "75%", "100%"], color=TEXT2)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2)
    ax.set_title("Foto lab vs foto lapangan", loc="left", color=TEXT, fontsize=11)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path(os.environ.get("AIRBLOOM_RAW_DIR", ROOT / "data/raw")) / "disease")
    ap.add_argument("--model-dir", type=Path, default=ROOT / "models/disease")
    ap.add_argument("--kb-dir", type=Path, default=ROOT / "data", help="folder berisi disease/classes.json")
    ap.add_argument("--out", type=Path, default=ROOT / "reports/disease")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--latency-n", type=int, default=100)
    ap.add_argument("--calib-split", default="pd_calib",
                    help="split untuk memilih ambang: pd_calib (seluruh PlantDoc train) atau pd_cal (bagian yang tidak dilatih)")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    classes = load_classes(args.kb_dir)
    ids = [c.id for c in classes]
    model = DiseaseModel.load(args.model_dir, classes)
    dev = torch.device(args.device)
    plants = sorted({c.plant_id for c in classes})

    # 1. Ambang dari PlantDoc train (kalibrasi). PlantDoc test tidak dipakai memilih apa pun.
    if args.calib_split == "pd_test":
        raise SystemExit("pd_test tidak boleh dipakai memilih ambang.")
    cal_l, cal_y = logits_for(model, folder_items(args.data / args.calib_split, ids), dev)
    cal_pred, cal_conf = masked_pred(model, cal_l, [classes[i].plant_id for i in cal_y])
    t = choose_threshold_precision(cal_conf, cal_pred == cal_y, THRESHOLDS, TARGET_PRECISION)
    for meta_path in (args.model_dir / "meta.json", args.out / "model_meta.json"):
        meta = json.loads((args.model_dir / "meta.json").read_text(encoding="utf-8"))
        meta["threshold"] = t
        meta["threshold_from"] = (f"PlantDoc train ({args.calib_split}), n={len(cal_y)}, "
                                  f"terkecil dengan jawaban >= {TARGET_PRECISION:.0%} benar")
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    model.threshold = t

    # 2. Uji PV dan PlantDoc.
    metrics, rows, figs = {"threshold": t, "threshold_rule": f"precision>={TARGET_PRECISION}",
                           "calibration_split": args.calib_split,
                           "calibration_n": int(len(cal_y))}, [], {}
    metrics["calib"] = summarize(model, cal_l, cal_y)[0]  # skor validasi lapangan, untuk memilih varian
    for split in ("pv_test", "pd_test"):
        l, y = logits_for(model, folder_items(args.data / split, ids), dev)
        res, cm, mpred, mconf, present = summarize(model, l, y)
        metrics[split] = res
        figs[split] = (cm, present, l, y, mpred, mconf)
        for i, (p, r, f) in enumerate(per_class_prf(cm)):
            if i in present:
                rows.append([split, ids[i], round(p, 4), round(r, 4), round(f, 4), int(cm[i].sum())])

    # 3. Penolakan dan OOD.
    _, _, pd_l, pd_y, pd_pred, pd_conf = figs["pd_test"]
    acc = pd_conf >= t
    # Foto PlantDoc diperiksa sebagai tiap tanaman lain (bukan tanaman aslinya): berapa persen ditolak.
    true_plants = np.array([classes[i].plant_id for i in pd_y])
    wrong = {}
    for wp in plants:
        other = true_plants != wp
        if other.any():
            _, c = masked_pred(model, pd_l[other], [wp] * int(other.sum()))
            wrong[wp] = float((c < t).mean())
    metrics["rejection"] = {
        "pd_test_coverage": float(acc.mean()) if len(acc) else 0.0,
        "pd_test_accuracy_accepted": float((pd_pred == pd_y)[acc].mean()) if acc.any() else 0.0,
        "wrong_plant_rejected_by_plant": wrong}
    metrics["ood"] = {}
    for name in ("ood_pv", "ood_pd"):
        l, _ = logits_for(model, flat_items(args.data / name), dev)
        by_plant = {}
        for pl in plants:
            _, conf = masked_pred(model, l, [pl] * len(l))
            by_plant[pl] = float((conf < t).mean()) if len(l) else 0.0
        metrics["ood"][name] = {"n": int(len(l)), "rejected_by_plant": by_plant}

    # 4. Latensi di CPU, seperti di laptop demo.
    model.model.to("cpu")
    sample = [p for p, _ in folder_items(args.data / "pd_test", ids) + folder_items(args.data / "pv_test", ids)]
    sample = sample[: args.latency_n + 5]
    times = []
    for k, path in enumerate(sample):
        with Image.open(path) as im:
            img = im.copy()
        t0 = time.perf_counter()
        model.diagnose(img, classes[0].plant_id)
        if k >= min(5, len(sample) - 1):
            times.append((time.perf_counter() - t0) * 1000)
    times.sort()
    metrics["latency_ms"] = {"device": "cpu", "n": len(times), "median": statistics.median(times),
                             "p95": times[min(len(times) - 1, int(0.95 * len(times)))]}
    metrics["model_size_mb"] = (args.model_dir / "model.pt").stat().st_size / 1e6
    metrics = round_all(metrics)
    (args.out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(args.out / "per_class.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["set", "class_id", "precision", "recall", "f1", "support"])
        w.writerows(rows)

    # 5. Grafik.
    plot_confusion(figs["pv_test"][0], ids, figs["pv_test"][1], "PlantVillage (foto lab), dengan info jenis tanaman",
                   args.out / "confusion_pv.png")
    plot_confusion(figs["pd_test"][0], ids, figs["pd_test"][1], "PlantDoc (foto lapangan), dengan info jenis tanaman",
                   args.out / "confusion_pd.png")
    plot_coverage(coverage_curve(pd_conf, pd_pred == pd_y, THRESHOLDS), t, args.out / "coverage_pd.png")
    plot_pv_vs_pd(metrics, args.out / "pv_vs_pd.png")

    # 6. Ringkasan.
    pd_items = folder_items(args.data / "pd_test", ids)
    fails = [(pd_items[k][0].name, ids[pd_y[k]], ids[pd_pred[k]], pd_conf[k])
             for k in range(len(pd_y)) if pd_pred[k] != pd_y[k]][:5]
    m = metrics
    lines = [
        "# Ringkasan evaluasi deteksi penyakit daun", "",
        "Dihasilkan otomatis oleh `scripts/eval_disease.py`. Jangan diedit tangan.", "",
        "| Data uji | Foto | Akurasi (tanpa info tanaman) | Akurasi (dengan info tanaman) | Macro-F1 (dengan info tanaman) |",
        "|---|---|---|---|---|",
        *(f"| {name} | {m[s]['n']} | {m[s]['unmasked']['accuracy']:.1%} | {m[s]['masked']['accuracy']:.1%} | "
          f"{m[s]['masked']['macro_f1']:.3f} |" for s, name in (("pv_test", "PlantVillage test (foto lab)"),
                                                               ("pd_test", "PlantDoc test (foto lapangan)"))),
        "", f"**Ambang penolakan:** {t:.2f}, dipilih dari {m['calibration_n']} foto PlantDoc train (`{m['calibration_split']}`, tidak dipakai melatih model ini): "
        f"ambang terkecil yang membuat foto yang dijawab minimal {TARGET_PRECISION:.0%} benar.", "",
        f"- PlantDoc test: {m['rejection']['pd_test_coverage']:.1%} foto dijawab, akurasi pada yang dijawab "
        f"{m['rejection']['pd_test_accuracy_accepted']:.1%}.",
        "", "**Penolakan per tanaman yang dipilih pengguna** (persen foto yang dijawab \"belum yakin\"):", "",
        "| Diperiksa sebagai | Foto PlantDoc tanaman lain | Daun tanaman lain (PV) | Daun tanaman lain (PlantDoc) |",
        "|---|---|---|---|",
        *(f"| {pl} | {m['rejection']['wrong_plant_rejected_by_plant'].get(pl, 0):.1%} | "
          f"{m['ood']['ood_pv']['rejected_by_plant'][pl]:.1%} | {m['ood']['ood_pd']['rejected_by_plant'][pl]:.1%} |"
          for pl in plants),
        "", f"Daun tanaman lain: PV n={m['ood']['ood_pv']['n']}, PlantDoc n={m['ood']['ood_pd']['n']}. "
        "Keyakinan dihitung atas semua 21 kelas, jadi tidak bergantung pada jumlah kelas tiap tanaman.", "",
        f"- Waktu per foto di CPU: median {m['latency_ms']['median']:.0f} ms, p95 {m['latency_ms']['p95']:.0f} ms. "
        f"Ukuran model {m['model_size_mb']:.1f} MB. (Hanya waktu model; belum termasuk membaca dan mengecilkan foto.)",
        "", f"Macro-F1 PlantDoc dirata-rata atas {m['pd_test']['classes_present']} kelas yang ada di PlantDoc test; "
        "lima kelas tidak punya padanan PlantDoc.", "",
        "## Contoh salah di PlantDoc test", "", "| File | Label | Prediksi | Keyakinan |", "|---|---|---|---|",
        *(f"| {a} | {b} | {c} | {d:.0%} |" for a, b, c, d in fails), "",
        "Grafik: `pv_vs_pd.png`, `confusion_pv.png`, `confusion_pd.png`, `coverage_pd.png`. "
        "Angka per kelas: `per_class.csv`.", ""]
    (args.out / "RINGKASAN.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
