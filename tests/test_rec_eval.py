import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import eval_rec  # noqa: E402

from airbloom.catalog import Catalog  # noqa: E402

DESC = ROOT / "data/rec/descriptions.jsonl"
NULLS = dict.fromkeys(("location", "light", "time", "goal", "hot", "quick_harvest"))


def test_extraction_metrics_counts_guesses():
    rows = [{"expected": {**NULLS, "location": "pekarangan"}, "got": {**NULLS, "location": "pekarangan"}, "seconds": 1.0},
            {"expected": {**NULLS, "light": "tinggi"}, "got": {**NULLS, "light": "sedang", "hot": True}, "seconds": 3.0}]
    m = eval_rec.extraction_metrics(rows)
    assert m["per_field"]["location"] == 1.0 and m["per_field"]["light"] == 0.5 and m["per_field"]["hot"] == 0.5
    assert m["guessed"] == 1  # hot diisi padahal tidak disebut
    assert m["mean"] == (1 + 0.5 + 1 + 1 + 0.5 + 1) / 6
    assert m["latency_median"] == 2.0


def test_ranking_metrics_real_data_runs():
    m = eval_rec.ranking_metrics(Catalog.load(ROOT / "data"), eval_rec.load_descriptions(DESC))
    assert m["n"] >= 24
    for system in ("hybrid", "baseline"):
        assert 0 <= m[system]["p@5"] <= 1 and 0 <= m[system]["ndcg@5"] <= 1
    assert sum(m["hybrid_vs_baseline"].values()) == m["n"]  # menang/seri/kalah per skenario


class Perfect:
    """Otak palsu: membaca cerita persis seperti label, tidak menulis alasan."""
    name = "otak-palsu"

    def __init__(self, rows):
        self.by_text = {r["text"]: r["expected"] for r in rows}

    def generate(self, system, prompt):
        for text, expected in self.by_text.items():
            if text in prompt:
                return json.dumps(expected)
        return "{}"


def test_run_end_to_end_with_fake_brain(tmp_path):
    rows = eval_rec.load_descriptions(DESC)
    m = eval_rec.run(ROOT / "data", DESC, tmp_path, [Perfect(rows)])
    assert m["extraction"]["otak-palsu"]["mean"] == 1.0 and m["extraction"]["otak-palsu"]["guessed"] == 0
    assert "kata-kunci" in m["extraction"]
    assert m["end_to_end"]["otak-palsu"]["p@5"] == m["ranking"]["hybrid"]["p@5"]
    assert m["explain_guarded"]["otak-palsu"] == m["explain_guarded"]["n"]  # semua jatuh ke templat
    assert m["end_to_end"]["otak-palsu"]["ask_back_ok"] == m["end_to_end"]["otak-palsu"]["ask_back_n"] == 5
    summary = (tmp_path / "RINGKASAN.md").read_text(encoding="utf-8")
    assert "belum diperiksa pemilik" in summary and "setelah melihat hasil" in summary
    for name in ("metrics.json", "RINGKASAN.md", "extraction.png", "ranking.png", "answers_otak-palsu.jsonl",
                 "reasons_otak-palsu.jsonl"):
        assert (tmp_path / name).is_file(), name


def test_extraction_metrics_counts_invalid():
    rows = [{"expected": NULLS, "got": NULLS, "seconds": 1.0, "invalid": ["location", "light"]},
            {"expected": NULLS, "got": NULLS, "seconds": 1.0, "invalid": []}]
    assert eval_rec.extraction_metrics(rows)["invalid"] == 2
