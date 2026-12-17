"""Bagi PlantDoc train (pd_calib) menjadi pd_train (75%, ikut melatih varian V2) dan pd_cal (25%, memilih ambang
dan epoch). Foto yang mirip foto pd_test dibuang; pd_calib dan pd_test tidak diubah.

Pakai:  python scripts/split_plantdoc.py --data D:\\airbloom-data\\disease
"""
import argparse
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from airbloom.disease_data import split_plantdoc  # noqa: E402
from airbloom.vision import IMAGE_EXT  # noqa: E402


def _items(split_dir: Path) -> list[tuple[Path, str]]:
    return [(p, d.name) for d in sorted(split_dir.iterdir()) if d.is_dir()
            for p in sorted(d.iterdir()) if p.suffix.lower() in IMAGE_EXT]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=Path(os.environ.get("AIRBLOOM_RAW_DIR", ROOT / "data/raw")) / "disease")
    ap.add_argument("--report", type=Path, default=ROOT / "reports/disease/plantdoc_split.json")
    ap.add_argument("--cal-frac", type=float, default=0.25)
    ap.add_argument("--max-dist", type=int, default=6)
    a = ap.parse_args(argv)
    train, cal, dropped = split_plantdoc(_items(a.data / "pd_calib"), [p for p, _ in _items(a.data / "pd_test")],
                                         a.cal_frac, seed=42, max_dist=a.max_dist)
    for name, items in (("pd_train", train), ("pd_cal", cal)):
        shutil.rmtree(a.data / name, ignore_errors=True)
        for path, label in items:
            (a.data / name / label).mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, a.data / name / label / path.name)
    report = {"max_hamming": a.max_dist, "cal_frac": a.cal_frac, "seed": 42,
              "dropped_near_test": len(dropped), "dropped_files": sorted(p.name for p in dropped),
              "pd_train": dict(sorted(Counter(lb for _, lb in train).items())),
              "pd_cal": dict(sorted(Counter(lb for _, lb in cal).items()))}
    a.report.parent.mkdir(parents=True, exist_ok=True)
    a.report.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"pd_train {len(train)}, pd_cal {len(cal)}, dibuang karena mirip foto uji {len(dropped)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
