import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import compare_disease as C  # noqa: E402


def variant(pv, pd, cal_f1, trained_on="plantvillage-color"):
    m = lambda acc, f1=0.5: {"n": 10, "masked": {"accuracy": acc, "macro_f1": f1}}  # noqa: E731
    return {"metrics": {"pv_test": m(pv), "pd_test": m(pd), "calib": m(0.5, cal_f1), "threshold": 0.7,
                        "rejection": {"pd_test_coverage": 0.3, "pd_test_accuracy_accepted": 0.8}},
            "meta": {"trained_on": trained_on, "aug": "strong", "selected_on": "pv_val"}}


def test_choose_takes_best_calibration_f1():
    vs = {"v0": variant(0.99, 0.41, 0.40), "v1": variant(0.99, 0.45, 0.48), "v2": variant(0.985, 0.60, 0.65)}
    assert C.choose(vs) == "v2"


def test_choose_rejects_variant_that_forgets_lab_photos():
    vs = {"v0": variant(0.99, 0.41, 0.40), "v2": variant(0.93, 0.70, 0.75)}  # PV turun 6 poin
    assert C.choose(vs) == "v0"


def test_choose_never_looks_at_test_set():
    a = {"v0": variant(0.99, 0.10, 0.40), "v1": variant(0.99, 0.90, 0.30)}
    assert C.choose(a) == "v0"  # pd_test v1 jauh lebih tinggi, tapi aturan hanya melihat kalibrasi


def test_write_lists_variants_and_choice(tmp_path):
    for name, v in {"v0": variant(0.99, 0.41, 0.40), "v2": variant(0.985, 0.60, 0.65, "x + pd_train x5")}.items():
        (tmp_path / name).mkdir()
        (tmp_path / name / "metrics.json").write_text(json.dumps(v["metrics"]), encoding="utf-8")
        (tmp_path / name / "model_meta.json").write_text(json.dumps(v["meta"]), encoding="utf-8")
    chosen = C.write(tmp_path, tmp_path / "out")
    md = (tmp_path / "out" / "VARIAN.md").read_text(encoding="utf-8")
    assert chosen == "v2" and "pd_train x5" in md and "**v2**" in md and "60%" in md
    assert "setelah melihat hasil" in md  # perubahan aturan diungkap, bukan disembunyikan
    assert (tmp_path / "out" / "varian.png").is_file()


def test_choose_accepts_small_lab_drop_for_big_field_gain():
    vs = {"v0": variant(0.994, 0.41, 0.38), "v1": variant(0.993, 0.40, 0.39), "v2": variant(0.966, 0.64, 0.71)}
    assert C.choose(vs) == "v2"
