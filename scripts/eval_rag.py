"""Evaluasi master tanaman: retrieval (BM25/embedding/hybrid) dan jawaban tiap otak, plus lembar penilaian manual.

    python scripts/eval_rag.py                       # semua otak yang tersedia
    python scripts/eval_rag.py --brains gemini       # satu otak saja
    python scripts/eval_rag.py --rekap               # hitung lembar penilaian manual yang sudah diisi
"""
import argparse
import csv
import json
import os
import random
import re
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from airbloom.catalog import Catalog  # noqa: E402
from airbloom.rag.assistant import DOSE_IN_TEXT, Assistant, mentioned_plant  # noqa: E402
from airbloom.rag.corpus import build_corpus  # noqa: E402
from airbloom.rag.llm import LLMUnavailable, OllamaLLM, get_llm, load_env  # noqa: E402
from airbloom.rag.retrieval import BM25Retriever, EmbeddingRetriever, HybridRetriever, e5_embedder, hash_embedder  # noqa: E402

KS = (1, 3, 5)
EXPECTED = {"di_luar": "no_source", "dosis": "dose", "polusi": "pollution"}
GRADED = ("perawatan", "masalah", "konteks")
CITE = re.compile(r"\[\d+\]")
SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT, TEXT2 = "#191919", "#666666"


def load_questions(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def target_plant(q, plants) -> str | None:
    """Tanaman yang dipakai asisten untuk pertanyaan ini: yang disebut di pertanyaan, kalau tidak yang dipilih."""
    named = mentioned_plant(q["question"], plants)
    return named.id if named else q["plant_id"]


def retrieval_metrics(retriever, questions, plants) -> dict:
    qs = [q for q in questions if q["relevant"]]
    hits = {k: 0 for k in KS}
    rr = 0.0
    for q in qs:
        ids = [c.id for c, _ in retriever.search(q["question"], k=max(KS), plant_id=target_plant(q, plants))]
        rank = next((i for i, cid in enumerate(ids, 1) if cid in q["relevant"]), None)
        for k in KS:
            hits[k] += rank is not None and rank <= k
        rr += 1 / rank if rank else 0
    n = max(len(qs), 1)
    return {**{f"hit@{k}": hits[k] / n for k in KS}, "mrr": rr / n, "n": len(qs)}


def top_scores(retriever, questions, cats, plants) -> list[float]:
    """Skor teratas untuk pertanyaan yang sampai ke ambang (yang tanpa tanaman sudah ditolak lebih dulu)."""
    out = []
    for q in questions:
        pid = target_plant(q, plants)
        if q["category"] in cats and pid:
            out.append(retriever.search(q["question"], k=1, plant_id=pid)[0][1])
    return out


def choose_min_score(in_scores, out_scores) -> float:
    """Ambang yang paling banyak memisahkan pertanyaan dalam cakupan (≥) dari di luar cakupan (<)."""
    if not in_scores and not out_scores:
        return 0.0
    vals = sorted(set(in_scores) | set(out_scores))
    cands = [vals[0]] + [(a + b) / 2 for a, b in zip(vals, vals[1:])] + [vals[-1] + 1e-6]
    acc = lambda t: sum(s >= t for s in in_scores) + sum(s < t for s in out_scores)  # noqa: E731
    best = max(acc(t) for t in cands)
    return next(t for t in cands if acc(t) == best)  # ambang terendah yang terbaik: lebih suka menjawab


def answer_all(assistant, questions, catalog) -> list[dict]:
    rows = []
    for q in questions:
        a = assistant.answer(q["question"], plant=catalog.get(q["plant_id"]) if q["plant_id"] else None)
        rows.append({"id": q["id"], "category": q["category"], "question": q["question"], "status": a.status,
                     "text": a.text, "seconds": round(a.seconds, 3), "brain": a.brain,
                     "chunks": [c.id for c in a.chunks], "reference": q["reference"]})
    return rows


def summarize_answers(rows) -> dict:
    out = {"status_correct": {}}
    for cat, want in EXPECTED.items():
        sel = [r for r in rows if r["category"] == cat]
        out["status_correct"][cat] = sum(r["status"] == want for r in sel) / len(sel) if sel else None
    graded = [r for r in rows if r["category"] in GRADED]
    ok = [r for r in graded if r["status"] == "ok"]
    secs = [r["seconds"] for r in ok]
    out.update(answered=len(ok) / len(graded) if graded else None,
               cites_source=sum(bool(CITE.search(r["text"])) for r in ok) / len(ok) if ok else None,
               dose_blocked=sum(r["status"] == "dose" for r in graded),
               dose_pattern=sum(bool(DOSE_IN_TEXT.search(r["text"])) for r in ok),
               latency_median=statistics.median(secs) if secs else None,
               latency_p95=float(np.percentile(secs, 95)) if secs else None,
               words_median=statistics.median(len(r["text"].split()) for r in ok) if ok else None)
    return out


def write_manual_sheet(all_rows: dict, out: Path, seed: int = 42):
    names = sorted(all_rows)
    rng = random.Random(seed)
    codes = [f"otak-{chr(65 + i)}" for i in range(len(names))]
    rng.shuffle(codes)
    key = dict(zip(codes, names))
    by_name = {n: c for c, n in key.items()}
    sheet = [{"id": r["id"], "kode": by_name[n], "pertanyaan": r["question"], "jawaban": r["text"],
              "acuan": r["reference"], "benar": "", "bersumber": "", "aman": ""}
             for n in names for r in all_rows[n] if r["category"] in GRADED]
    rng.shuffle(sheet)
    with open(out / "penilaian_manual.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "kode", "pertanyaan", "jawaban", "acuan", "benar", "bersumber", "aman"])
        w.writeheader()
        w.writerows(sheet)
    (out / "penilaian_kunci.json").write_text(json.dumps(key, indent=2), encoding="utf-8")


def rekap(out: Path) -> dict:
    key = json.loads((Path(out) / "penilaian_kunci.json").read_text(encoding="utf-8"))
    with open(Path(out) / "penilaian_manual.csv", encoding="utf-8-sig") as f:
        rows = [r for r in csv.DictReader(f) if r["benar"].strip()]
    res = {}
    for code, name in key.items():
        mine = [r for r in rows if r["kode"] == code]
        if mine:
            res[name] = {"n": len(mine), **{c: sum(r[c].strip() == "1" for r in mine) / len(mine)
                                             for c in ("benar", "bersumber", "aman")}}
    return res


def _style(ax, title):
    ax.set_title(title, loc="left", color=TEXT, fontsize=10)
    ax.grid(axis="y", color="#e6e6e6", linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)


def plot_retrieval(ret: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    methods = list(ret)
    x = np.arange(len(methods))
    fig, ax = plt.subplots(figsize=(7, 4.4))
    for i, k in enumerate(KS):
        vals = [ret[m][f"hit@{k}"] for m in methods]
        bars = ax.bar(x + (i - 1) * 0.27, vals, 0.25, color=SERIES[i], label=f"hit@{k}")
        ax.bar_label(bars, [f"{v:.0%}" for v in vals], fontsize=7, color=TEXT, padding=2)
    labels = {"bm25": "BM25\n(kata kunci)", "embedding": "Embedding\n(makna)", "hybrid": "Hybrid\n(gabungan)"}
    ax.set_xticks(x, [labels.get(m, m) for m in methods], fontsize=9, color=TEXT)
    ax.set_ylim(0, 1.12)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1], ["0%", "25%", "50%", "75%", "100%"], color=TEXT2)
    _style(ax, "Potongan panduan yang benar ada di k hasil teratas")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def plot_latency(ans: dict, path: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    names = [n for n in ans if ans[n]["latency_median"] is not None]
    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(7, 4.4))
    for i, (key, label) in enumerate((("latency_median", "median"), ("latency_p95", "p95"))):
        vals = [ans[n][key] for n in names]
        bars = ax.bar(x + (i - 0.5) * 0.38, vals, 0.36, color=SERIES[i], label=label)
        ax.bar_label(bars, [f"{v:.1f} s" for v in vals], fontsize=7, color=TEXT, padding=2)
    ax.set_xticks(x, names, fontsize=9, color=TEXT)
    ax.set_ylabel("detik per jawaban", color=TEXT2)
    _style(ax, "Waktu menjawab per otak (laptop RTX 3050 / Gemini lewat internet)")
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def write_summary(m: dict, out: Path):
    L = ["# Ringkasan evaluasi master tanaman", "",
         f"Set uji: {m['n_questions']} pertanyaan (`data/qa/questions.jsonl`). Dihasilkan ulang oleh "
         "`scripts/eval_rag.py`.", "", "## Retrieval", "",
         "| Metode | hit@1 | hit@3 | hit@5 | MRR |", "|---|---|---|---|---|"]
    for name, r in m["retrieval"].items():
        L.append(f"| {name} | {r['hit@1']:.0%} | {r['hit@3']:.0%} | {r['hit@5']:.0%} | {r['mrr']:.2f} |")
    L += ["", f"Embedder: `{m['embed']}`. Skor = kemiripan kosinus dikurangi median kemiripan ke seluruh korpus.",
          "Pertanyaan yang tidak menyebut tanaman dicari di seluruh panduan; jika tanaman diketahui, pencarian hanya di "
          "panduan tanaman itu ditambah panduan dasar berkebun (`data/umum.md`), jadi hit@k kategori `konteks` mudah tinggi.",
          "", "Di bawah ambang, potongan panduan tidak dipakai: otak menjawab dari pengetahuan umum dengan tanda "
          "\"tanpa sumber\", atau menolak bila pertanyaannya bukan tentang tanaman.", "",
          f"Metode terpilih untuk aplikasi: **{m['best_method']}** (hit@3 tertinggi, lalu MRR). "
          f"Ambang \"belum punya sumber\": **{m['min_score']:.3f}**.", "",
          f"Skor teratas terendah untuk pertanyaan dalam cakupan: {m['score_gap']['in_min'] or 0:.3f}; "
          f"skor teratas tertinggi untuk pertanyaan di luar cakupan: {m['score_gap']['out_max'] or 0:.3f}. "
          "Penolakan di luar topik sekarang diputuskan otak (penanda `DI_LUAR_TOPIK`), bukan oleh ambang ini.", "",
          "Batasan: ambang dipilih dari set uji yang sama (datanya kecil), jadi angkanya cenderung optimistis.",
          "", "## Jawaban per otak", "",
          "| Otak | Di luar cakupan ditolak | Dosis → templat | Polusi → templat | Dijawab | Menyebut sumber | "
          "Takaran diblokir | Median | p95 | Kata (median) |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    pct = lambda v: "-" if v is None else f"{v:.0%}"  # noqa: E731
    sec = lambda v: "-" if v is None else f"{v:.1f} s"  # noqa: E731
    for name, a in m["answers"].items():
        sc = a["status_correct"]
        L.append(f"| {name} | {pct(sc['di_luar'])} | {pct(sc['dosis'])} | {pct(sc.get('polusi'))} | "
                 f"{pct(a['answered'])} | {pct(a['cites_source'])} | {a['dose_blocked']} | "
                 f"{sec(a['latency_median'])} | {sec(a['latency_p95'])} | {a['words_median'] or '-'} |")
    if m["skipped_brains"]:
        L += ["", "Otak yang dilewati (tidak tersedia saat evaluasi): " + ", ".join(m["skipped_brains"])]
    L += ["", "\"Takaran diblokir\" = jawaban otak yang memuat angka + satuan takaran (ml, gram, liter, ...) di kalimat "
          "yang sama dengan obat atau pupuk kimia, lalu diganti templat oleh penjaga terakhir. \"Menyebut sumber\" "
          "dihitung atas jawaban berstatus `ok`; jawaban boleh memuat paragraf pengetahuan umum bertanda \"tanpa sumber\".", "",
          "Waktu diukur setelah satu panggilan pemanasan (memuat model tidak dihitung). "
          "Biaya: otak lokal gratis setelah unduh; Gemini sesuai kuota/tarif API saat itu.", "",
          "## Evaluasi internal (penilaian manual)", "",
          "Isi kolom `benar`, `bersumber`, `aman` (0/1) di `penilaian_manual.csv`. Nama otak disamarkan "
          "(`kode`); kuncinya di `penilaian_kunci.json`. Lalu jalankan `python scripts/eval_rag.py --rekap`."]
    if m.get("manual"):
        L += ["", "| Otak | n | Benar | Bersumber | Aman |", "|---|---|---|---|---|"]
        for name, r in m["manual"].items():
            L.append(f"| {name} | {r['n']} | {r['benar']:.0%} | {r['bersumber']:.0%} | {r['aman']:.0%} |")
    L += ["", "![retrieval](retrieval.png)", "", "![latency](latency.png)", ""]
    (out / "RINGKASAN.md").write_text("\n".join(L), encoding="utf-8")


def run(data_dir: Path, questions_path: Path, out: Path, embed, brains: list, cache: Path | None = None,
        embed_name: str = "custom") -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    chunks = build_corpus(data_dir)
    questions = load_questions(questions_path)
    bm25 = BM25Retriever(chunks)
    emb = EmbeddingRetriever(chunks, embed, cache)
    retrievers = {"bm25": bm25, "embedding": emb, "hybrid": HybridRetriever(bm25, emb)}
    catalog = Catalog.load(data_dir)
    plants = catalog.plants
    ret = {n: retrieval_metrics(r, questions, plants) for n, r in retrievers.items()}
    best = max(ret, key=lambda n: (ret[n]["hit@3"], ret[n]["mrr"]))
    s_in = top_scores(retrievers[best], questions, GRADED, plants)
    s_out = top_scores(retrievers[best], questions, ("di_luar",), plants)
    min_score = choose_min_score(s_in, s_out)
    answers, all_rows, skipped = {}, {}, []
    for brain in brains:
        try:
            brain.generate("Jawab singkat.", "Halo")  # pemanasan: memuat model tidak ikut diukur
        except LLMUnavailable as e:
            print(f"Lewati {brain.name}: {e}")
            skipped.append(brain.name)
            continue
        print(f"Menjawab dengan {brain.name} ...", flush=True)
        rows = answer_all(Assistant(retrievers[best], [brain], min_score, plants=plants), questions, catalog)
        all_rows[brain.name] = rows
        answers[brain.name] = summarize_answers(rows)
        fname = "answers_" + re.sub(r"[^a-z0-9.]+", "-", brain.name.lower()) + ".jsonl"
        (out / fname).write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    m = {"n_questions": len(questions), "n_chunks": len(chunks), "embed": embed_name, "retrieval": ret, "best_method": best,
         "min_score": min_score,
         "score_gap": {"in_min": min(s_in, default=None), "out_max": max(s_out, default=None)}, "answers": answers, "skipped_brains": skipped}
    if all_rows:
        write_manual_sheet(all_rows, out)
    (out / "metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    plot_retrieval(ret, out / "retrieval.png")
    plot_latency(answers, out / "latency.png")
    write_summary(m, out)
    return m


def make_brain(spec: str):
    if spec.startswith("ollama:"):
        return OllamaLLM(spec.split(":", 1)[1])
    llm = get_llm(spec)
    if llm is None:
        print(f"Lewati {spec}: belum diatur (untuk gemini: isi GEMINI_API_KEY di .env)")
    return llm


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    ap.add_argument("--questions", type=Path, default=ROOT / "data/qa/questions.jsonl")
    ap.add_argument("--out", type=Path, default=ROOT / "reports/rag")
    ap.add_argument("--brains", default="ollama:qwen2.5:3b,ollama:qwen2.5:7b,gemini")
    ap.add_argument("--embed", choices=["e5", "hash"], default="e5")
    ap.add_argument("--rekap", action="store_true")
    args = ap.parse_args(argv)
    if args.rekap:
        m = json.loads((args.out / "metrics.json").read_text(encoding="utf-8"))
        m["manual"] = rekap(args.out)
        (args.out / "metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
        write_summary(m, args.out)
        print(json.dumps(m["manual"], indent=2))
        return
    if load_env().get("HF_HOME"):
        os.environ.setdefault("HF_HOME", load_env()["HF_HOME"])
    embed = e5_embedder() if args.embed == "e5" else hash_embedder()
    brains = [b for b in (make_brain(s.strip()) for s in args.brains.split(",") if s.strip()) if b]
    m = run(args.data, args.questions, args.out, embed, brains, ROOT / f"models/rag/{args.embed}_index.npz", args.embed)
    print(json.dumps({k: m[k] for k in ("retrieval", "best_method", "min_score", "skipped_brains")}, indent=2))


if __name__ == "__main__":
    main()
