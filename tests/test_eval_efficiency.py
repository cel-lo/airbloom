import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import eval_efficiency as E  # noqa: E402


def test_peak_mb_reads_this_process():
    assert 5 < E.peak_mb() < 100_000


def test_ollama_usage_from_api_ps():
    ps = {"models": [{"name": "qwen2.5:7b", "size": 5_400_000_000, "size_vram": 4_590_000_000}]}
    assert E.ollama_usage(ps) == [{"name": "qwen2.5:7b", "size_mb": 5150.0, "gpu_share": 0.85}]
    assert E.ollama_usage({"models": []}) == []


def test_summary_lists_every_feature_and_brain(tmp_path):
    m = {"device": "cpu",
         "features": {"rekomendasi": {"load_s": 0.1, "call_ms": 0.5, "peak_mb": 60.0},
                      "penyakit": {"load_s": 1.2, "call_ms": 40.0, "peak_mb": 420.0}},
         "ollama": [{"name": "qwen2.5:7b", "size_mb": 5150.0, "gpu_share": 0.85}]}
    E.write_summary(m, tmp_path)
    text = (tmp_path / "RINGKASAN.md").read_text(encoding="utf-8")
    assert E.FEATURES["rekomendasi"] in text and E.FEATURES["penyakit"] in text
    assert "qwen2.5:7b" in text and "85%" in text


def test_sample_story_is_complete_enough_to_rank():
    from airbloom.rec.criteria import keyword_criteria, missing_required
    assert missing_required(keyword_criteria(E.SAMPLE_STORY)) == []
