"""Evaluasi rekomendasi: ketepatan membaca kriteria per otak, dan P@5/NDCG@5 pemeringkatan vs baseline.

    python scripts/eval_rec.py                          # semua otak yang tersedia
    python scripts/eval_rec.py --brains ollama:qwen2.5:3b
"""
import argparse
import json
import re
import statistics
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from eval_rag import SERIES, TEXT, TEXT2, _style, make_brain  # noqa: E402

from airbloom.catalog import Catalog  # noqa: E402
from airbloom.metrics import ndcg_at_k, precision_at_k  # noqa: E402
from airbloom.rag.llm import LLMUnavailable  # noqa: E402
from airbloom.rec.criteria import FIELDS, Criteria, extract_criteria, missing_required  # noqa: E402
from airbloom.rec.explain import explain, template_reason  # noqa: E402
from airbloom.rec.rank import WEIGHTS, baseline, recommend  # noqa: E402

K = 5
KEYWORDS = "kata-kunci"
COLORS = [*SERIES, "#f2a600"]
FIELD_LABEL = {"location": "Tempat", "light": "Cahaya", "time": "Waktu luang", "goal": "Tujuan",
               "hot": "Panas", "quick_harvest": "Cepat panen"}


def load_descriptions(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def _rankable(rows):
    return [r for r in rows if r["expected"]["location"] and r["expected"]["light"] and r.get("relevant")]


def _ranks(ids_list, rows) -> dict:
    return {f"p@{K}": float(np.mean([precision_at_k(ids, r["relevant"], K) for ids, r in zip(ids_list, rows)])),
            f"ndcg@{K}": float(np.mean([ndcg_at_k(ids, r["relevant"], K) for ids, r in zip(ids_list, rows)]))}


def extraction_metrics(rows) -> dict:
    per_field = {f: sum(r["got"][f] == r["expected"][f] for r in rows) / len(rows) for f in FIELDS}
    secs = sorted(r["seconds"] for r in rows)
    return {"per_field": per_field, "mean": sum(per_field.values()) / len(FIELDS),
            "guessed": sum(r["expected"][f] is None and r["got"][f] is not None for r in rows for f in FIELDS),
            "invalid": sum(len(r.get("invalid", ())) for r in rows),
            "latency_median": statistics.median(secs),
            "latency_p95": float(np.percentile(secs, 95))}


def ranking_metrics(catalog, rows) -> dict:
    rows = _rankable(rows)
    crit = [Criteria(**r["expected"]) for r in rows]
    hybrid = [[s.plant.id for s in recommend(catalog.plants, c, K).items] for c in crit]
    base = [[p.id for p in baseline(catalog.plants, c, K)] for c in crit]
    h = [ndcg_at_k(ids, r["relevant"], K) for ids, r in zip(hybrid, rows)]
    b = [ndcg_at_k(ids, r["relevant"], K) for ids, r in zip(base, rows)]
    duel = {"menang": sum(x > y + 1e-9 for x, y in zip(h, b)), "seri": sum(abs(x - y) <= 1e-9 for x, y in zip(h, b)),
            "kalah": sum(x < y - 1e-9 for x, y in zip(h, b))}
    return {"n": len(rows), "hybrid": _ranks(hybrid, rows), "baseline": _ranks(base, rows), "hybrid_vs_baseline": duel}


def _end_to_end(catalog, all_rows, got: dict) -> dict:
    rows = _rankable(all_rows)
    ids = []
    for r in rows:
        c = Criteria(**got[r["id"]])
        ids.append([] if missing_required(c) else [s.plant.id for s in recommend(catalog.plants, c, K).items])
    under = [r for r in all_rows if not (r["expected"]["location"] and r["expected"]["light"])]
    return {**_ranks(ids, rows), "asked_back": sum(not x for x in ids),
            "ask_back_ok": sum(bool(missing_required(Criteria(**got[r["id"]]))) for r in under), "ask_back_n": len(under)}


def _plot(path: Path, groups: list[str], series: dict, title: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    x, n = np.arange(len(groups)), len(series)
    width = 0.8 / n
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for i, (label, vals) in enumerate(series.items()):
        bars = ax.bar(x + (i - (n - 1) / 2) * width, vals, width * 0.92, color=COLORS[i], label=label)
        ax.bar_label(bars, [f"{v:.0%}" for v in vals], fontsize=6, color=TEXT, padding=2)
    ax.set_xticks(x, groups, fontsize=9, color=TEXT)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"], color=TEXT2)
    _style(ax, title)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=min(n, 4))
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def _pct(v):
    return f"{v:.0%}"


def write_summary(m: dict, out: Path):
    ex, rk = m["extraction"], m["ranking"]
    L = ["# Ringkasan evaluasi rekomendasi", "",
         f"Evaluasi internal: {m['n_descriptions']} deskripsi uji (`data/rec/descriptions.jsonl`). Kriteria acuan dan "
         "label relevansi disusun Claude dari panduan bersumber dan belum diperiksa pemilik proyek. Label untuk 20 tanaman awal "
         "ditulis sebelum kode pemeringkatan, tetapi setelah rumus skor direncanakan oleh penyusun yang sama. Label untuk "
         "11 tanaman Tahap 5 ditambahkan setelah kode pemeringkatan dan hasil evaluasi sebelumnya sudah terlihat.", "",
         "## Membaca kriteria dari cerita", "",
         "| Otak | " + " | ".join(FIELD_LABEL[f] for f in FIELDS) + " | Rata-rata | Menebak | Tidak sah | Gagal → kata kunci | Median | p95 |",
         "|---" * (len(FIELDS) + 7) + "|"]
    for name, e in ex.items():
        L.append(f"| {name} | " + " | ".join(_pct(e["per_field"][f]) for f in FIELDS)
                 + f" | **{_pct(e['mean'])}** | {e['guessed']} | {e['invalid']} | {m['fallback'].get(name, 0)} | "
                 f"{e['latency_median']:.1f} s | {e['latency_p95']:.1f} s |")
    L += ["", "\"Menebak\" = field yang tidak disebut di cerita tetapi tetap diisi. \"Tidak sah\" = nilai di luar skema yang dibuang menjadi null. \"Gagal → kata kunci\" = jawaban otak "
          "tidak bisa dibaca sehingga dipakai pembaca kata kunci.", "",
          "Catatan jujur: pola pembaca kata kunci ditulis sambil melihat 30 deskripsi ini, jadi angkanya optimistis "
          "(terlalu cocok dengan set uji). Bobot model LLM tidak dilatih dengan set uji, tetapi prompt dan pembaca "
          "jawabannya diperbaiki setelah melihat hasil di set uji ini, jadi angka LLM juga sedikit optimistis.", "",
          f"## Pemeringkatan (kriteria acuan, {rk['n']} skenario)", "",
          f"| Sistem | P@{K} | NDCG@{K} |", "|---|---|---|",
          f"| Baseline: filter + abjad | {rk['baseline'][f'p@{K}']:.2f} | {rk['baseline'][f'ndcg@{K}']:.2f} |",
          f"| Hybrid: filter + skor berbobot | {rk['hybrid'][f'p@{K}']:.2f} | {rk['hybrid'][f'ndcg@{K}']:.2f} |", "",
          f"Bobot skor: kesulitan vs waktu luang {WEIGHTS['difficulty']}, panas {WEIGHTS['heat']}, cepat panen "
          f"{WEIGHTS['harvest']}. Atribut yang tidak diketahui tidak mendapat poin.", "",
          f"Per skenario (NDCG@{K}), hybrid vs baseline: menang {rk['hybrid_vs_baseline']['menang']}, seri "
          f"{rk['hybrid_vs_baseline']['seri']}, kalah {rk['hybrid_vs_baseline']['kalah']}. Sampelnya kecil, jadi selisih "
          "rata-rata di atas belum tentu bermakna.", "",
          "## Ujung ke ujung (cerita → kriteria otak → peringkat)", "",
          f"| Otak | P@{K} | NDCG@{K} | Ditanya balik (keliru) | Tanya balik yang benar |", "|---|---|---|---|---|"]
    for name, e in m["end_to_end"].items():
        L.append(f"| {name} | {e[f'p@{K}']:.2f} | {e[f'ndcg@{K}']:.2f} | {e['asked_back']} | "
                 f"{e['ask_back_ok']}/{e['ask_back_n']} |")
    g = m["explain_guarded"]
    L += ["", "## Alasan", "", f"Dari {g['n']} alasan tanaman, jumlah yang diganti templat karena gagal penjaga "
          "fakta atau tidak terbaca:", ""]
    L += [f"- {name}: {v}" for name, v in g.items() if name != "n"]
    if m["skipped_brains"]:
        L += ["", "Otak yang dilewati (tidak tersedia saat evaluasi): " + ", ".join(m["skipped_brains"])]
    L += ["", "Grafik: `extraction.png`, `ranking.png`. Dihasilkan ulang dengan `python scripts/eval_rec.py`."]
    (out / "RINGKASAN.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def run(data_dir: Path, desc_path: Path, out: Path, brains: list) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    catalog, rows = Catalog.load(data_dir), load_descriptions(desc_path)
    rankable = _rankable(rows)
    ex, e2e, fallback, skipped = {}, {}, {}, []
    guarded = {"n": 0}
    gold = [recommend(catalog.plants, Criteria(**r["expected"]), K).items for r in rankable]
    guarded["n"] = sum(len(items) for items in gold)
    for brain in [None, *brains]:
        if brain is not None:
            try:
                brain.generate("Jawab singkat.", "Halo")  # pemanasan: memuat model tidak ikut diukur
            except LLMUnavailable as e:
                print(f"Lewati {brain.name}: {e}")
                skipped.append(brain.name)
                continue
        name = brain.name if brain else KEYWORDS
        print(f"Membaca cerita dengan {name} ...", flush=True)
        results = []
        for r in rows:
            got = extract_criteria(r["text"], [brain] if brain else [])
            results.append({"id": r["id"], "text": r["text"], "expected": r["expected"],
                            "got": asdict(got.criteria), "invalid": list(got.invalid), "brain": got.brain, "seconds": got.seconds})
        ex[name] = extraction_metrics(results)
        fallback[name] = sum(x["brain"] != name for x in results)
        e2e[name] = _end_to_end(catalog, rows, {x["id"]: x["got"] for x in results})
        if brain is not None:
            guarded[name], said = 0, []
            for r, items in zip(rankable, gold):
                reasons, _ = explain(items, [brain])
                for s in items:
                    templ = reasons[s.plant.id] == template_reason(s)
                    guarded[name] += templ
                    said.append({"id": r["id"], "plant": s.plant.id, "text": reasons[s.plant.id], "template": templ})
            rname = "reasons_" + re.sub(r"[^a-z0-9.]+", "-", name.lower()) + ".jsonl"
            (out / rname).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in said), encoding="utf-8")
        fname = "answers_" + re.sub(r"[^a-z0-9.]+", "-", name.lower()) + ".jsonl"
        (out / fname).write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in results), encoding="utf-8")
    m = {"n_descriptions": len(rows), "k": K, "weights": WEIGHTS, "extraction": ex, "fallback": fallback,
         "ranking": ranking_metrics(catalog, rows), "end_to_end": e2e, "explain_guarded": guarded,
         "skipped_brains": skipped}
    (out / "metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    _plot(out / "extraction.png", [*(FIELD_LABEL[f] for f in FIELDS), "Rata-rata"],
          {n: [*e["per_field"].values(), e["mean"]] for n, e in ex.items()},
          "Field kriteria yang terbaca benar dari 30 cerita pengguna")
    rk = m["ranking"]
    _plot(out / "ranking.png", [f"P@{K}", f"NDCG@{K}"],
          {"Baseline (filter + abjad)": list(rk["baseline"].values()),
           "Hybrid (filter + skor berbobot)": list(rk["hybrid"].values())},
          f"Kualitas 5 saran teratas, {rk['n']} skenario berlabel (evaluasi internal)")
    write_summary(m, out)
    return m


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--descriptions", type=Path, default=ROOT / "data/rec/descriptions.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "reports/rec")
    ap.add_argument("--brains", default="ollama:qwen2.5:3b,ollama:qwen2.5:7b,gemini")
    args = ap.parse_args(argv)
    brains = [b for b in (make_brain(s.strip()) for s in args.brains.split(",") if s.strip()) if b]
    m = run(args.data, args.descriptions, args.out, brains)
    print(json.dumps({k: m[k] for k in ("ranking", "skipped_brains")}, indent=2))
    print({n: round(e["mean"], 3) for n, e in m["extraction"].items()})


if __name__ == "__main__":
    main()
