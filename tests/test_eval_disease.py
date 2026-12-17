import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

from test_disease import save_model
from airbloom.disease_classes import load_classes

ROOT = Path(__file__).parent.parent


def test_eval_end_to_end_tiny(tmp_path):
    kb = tmp_path / "kb"
    (kb / "disease").mkdir(parents=True)
    raw = [{"id": cid, "plant_id": cid.split("-")[0], "name": cid, "healthy": "sehat" in cid, "pv_label": cid,
            "plantdoc_folder": None, "summary": "s", "actions": [], "sources": []}
           for cid in ("cabai-sehat", "tomat-a", "tomat-sehat")]
    (kb / "disease/classes.json").write_text(json.dumps(raw), encoding="utf-8")
    classes = load_classes(kb)
    data = tmp_path / "data"
    for split in ("pv_test", "pd_calib", "pd_cal", "pd_test"):
        for i, c in enumerate(classes):
            (data / split / c.id).mkdir(parents=True)
            for k in range(3):
                Image.new("RGB", (80, 80), (90 * i, 40 * k, 50)).save(data / split / c.id / f"{k}.jpg")
    for name in ("ood_pv", "ood_pd"):
        (data / name).mkdir()
        Image.new("RGB", (80, 80), "red").save(data / name / "x.jpg")
    model_dir, out = tmp_path / "model", tmp_path / "rep"
    save_model(model_dir, classes)
    r = subprocess.run([sys.executable, str(ROOT / "scripts/eval_disease.py"), "--data", str(data),
                        "--model-dir", str(model_dir), "--kb-dir", str(kb), "--out", str(out),
                        "--device", "cpu", "--latency-n", "3"], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    metrics = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    for key in ("pv_test", "pd_test", "threshold", "ood", "latency_ms", "rejection"):
        assert key in metrics
    assert set(metrics["ood"]["ood_pv"]["rejected_by_plant"]) == {"cabai", "tomat"}
    assert set(metrics["rejection"]["wrong_plant_rejected_by_plant"]) == {"cabai", "tomat"}
    assert json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))["threshold"] is not None
    for name in ("per_class.csv", "confusion_pv.png", "confusion_pd.png", "coverage_pd.png", "pv_vs_pd.png",
                 "RINGKASAN.md", "model_meta.json"):
        assert (out / name).is_file(), name


def test_eval_calibrates_on_chosen_split(tmp_path):
    kb = tmp_path / "kb"
    (kb / "disease").mkdir(parents=True)
    raw = [{"id": cid, "plant_id": cid.split("-")[0], "name": cid, "healthy": "sehat" in cid, "pv_label": cid,
            "plantdoc_folder": None, "summary": "s", "actions": [], "sources": []}
           for cid in ("cabai-sehat", "tomat-a")]
    (kb / "disease/classes.json").write_text(json.dumps(raw), encoding="utf-8")
    classes = load_classes(kb)
    data = tmp_path / "data"
    for split, n in (("pv_test", 2), ("pd_cal", 2), ("pd_test", 2)):  # tanpa pd_calib sama sekali
        for i, c in enumerate(classes):
            (data / split / c.id).mkdir(parents=True)
            for k in range(n):
                Image.new("RGB", (80, 80), (90 * i, 40 * k, 50)).save(data / split / c.id / f"{k}.jpg")
    for name in ("ood_pv", "ood_pd"):
        (data / name).mkdir()
    model_dir, out = tmp_path / "model", tmp_path / "rep"
    save_model(model_dir, classes)
    r = subprocess.run([sys.executable, str(ROOT / "scripts/eval_disease.py"), "--data", str(data),
                        "--model-dir", str(model_dir), "--kb-dir", str(kb), "--out", str(out),
                        "--device", "cpu", "--latency-n", "2", "--calib-split", "pd_cal"],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    metrics = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["calibration_split"] == "pd_cal" and metrics["calibration_n"] == 4
    assert set(metrics["calib"]["masked"]) == {"accuracy", "macro_f1"}  # dipakai memilih varian
    assert "pd_cal" in json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))["threshold_from"]
