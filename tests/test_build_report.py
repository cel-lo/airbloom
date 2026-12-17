import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_report as B  # noqa: E402

FAKE = {
    "disease": {"pv_test": {"n": 10, "masked": {"accuracy": 0.994, "macro_f1": 0.99}},
                "pd_test": {"n": 5, "masked": {"accuracy": 0.412, "macro_f1": 0.4}},
                "rejection": {"pd_test_coverage": 0.147, "pd_test_accuracy_accepted": 0.5},
                "latency_ms": {"median": 41.8}, "model_size_mb": 16.4},
    "rag": {"n_questions": 57, "best_method": "embedding",
            "retrieval": {"bm25": {"hit@3": 0.93, "mrr": 0.86}, "embedding": {"hit@3": 1.0, "mrr": 0.94}},
            "answers": {"ollama:qwen2.5:7b": {"cites_source": 1.0, "latency_median": 6.17}}},
    "rec": {"n_descriptions": 30,
            "extraction": {"kata-kunci": {"mean": 0.99}, "ollama:qwen2.5:7b": {"mean": 0.93}},
            "ranking": {"hybrid": {"p@5": 0.57, "ndcg@5": 0.74}, "baseline": {"p@5": 0.52, "ndcg@5": 0.69},
                        "hybrid_vs_baseline": {"menang": 10, "seri": 10, "kalah": 5}}},
}


def _write(tmp_path, metrics):
    for comp, m in metrics.items():
        (tmp_path / comp).mkdir()
        (tmp_path / comp / "metrics.json").write_text(json.dumps(m), encoding="utf-8")


def test_rows_take_numbers_from_metrics(tmp_path):
    _write(tmp_path, FAKE)
    rows = B.rows(B.collect(tmp_path))
    text = " ".join(" ".join(r) for r in rows)
    assert "99.4%" in text and "41.2%" in text  # akurasi PlantVillage dan PlantDoc
    assert "100%" in text and "0.74" in text and "10/10/5" in text


def test_missing_component_is_reported_not_invented(tmp_path):
    _write(tmp_path, {"disease": FAKE["disease"]})
    rows = B.rows(B.collect(tmp_path))
    assert any("belum ada" in r[2] for r in rows if r[0] == "Master tanaman")


def test_build_writes_report_and_chart(tmp_path):
    _write(tmp_path, FAKE)
    B.build(tmp_path)
    assert (tmp_path / "grafik_gabungan.png").stat().st_size > 10_000
    md = (tmp_path / "LAPORAN_ANGKA.md").read_text(encoding="utf-8")
    assert "evaluasi internal" in md and "grafik_gabungan.png" in md
