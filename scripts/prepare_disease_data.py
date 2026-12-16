"""Unduh PlantVillage (warna) dan PlantDoc, lalu susun folder per split per kelas.

Pakai:  python scripts/prepare_disease_data.py --root D:\\airbloom-data
Hasil:  <root>/disease/{pv_train,pv_val,pv_test,pd_calib,pd_test}/<class_id>/*  dan  <root>/disease/{ood_pv,ood_pd}/*
"""
import argparse
import csv
import io
import json
import os
import random
import re
import sys
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from airbloom.disease_classes import load_classes  # noqa: E402
from airbloom.disease_data import drop_duplicates, leaf_split, pv_leaf_id  # noqa: E402

HF = "https://huggingface.co/datasets/mohanty/PlantVillage/resolve/main"
PV_FILES = {"plantvillage-data.zip": f"{HF}/data.zip", "color_train.txt": f"{HF}/splits/color_train.txt",
            "color_test.txt": f"{HF}/splits/color_test.txt", "leaf-map.json": f"{HF}/leaf_grouping/leaf-map.json"}
PD_URL = "https://codeload.github.com/pratikkayal/PlantDoc-Dataset/zip/refs/heads/master"
SPLITS = ("pv_train", "pv_val", "pv_test", "pd_calib", "pd_test")
VAL_FRAC, SEED, OOD_PV_MAX = 0.15, 42, 1500


def download(url: str, dest: Path) -> Path:
    if dest.is_file() and dest.stat().st_size > 0:
        return dest
    print(f"Mengunduh {url} ...", flush=True)
    part = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url) as r, open(part, "wb") as f:
        total, done = int(r.headers.get("Content-Length") or 0), 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
            if total and done % (100 << 20) < (1 << 20):
                print(f"  {done >> 20} / {total >> 20} MB", flush=True)
    part.replace(dest)
    return dest


def valid_image(data: bytes) -> bool:
    try:
        with Image.open(io.BytesIO(data)) as im:
            im.verify()
        return True
    except Exception:
        return False


def write(dest_dir: Path, name: str, data: bytes) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    # nama file PlantDoc kadang berisi '?' atau sangat panjang: amankan untuk Windows dan hindari tabrakan
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", name)[-100:].lstrip("._") or "img"
    if not stem.lower().endswith((".jpg", ".jpeg", ".png")):
        stem += ".jpg"  # PIL membaca isi, bukan ekstensi
    path, k = dest_dir / stem, 1
    while path.exists():
        path, k = dest_dir / f"{k}_{stem}", k + 1
    path.write_bytes(data)
    return path


def prepare_pv(dl: Path, out: Path, classes) -> Counter:
    by_label = {c.pv_label: c.id for c in classes}
    leaf_map = json.loads((dl / "leaf-map.json").read_text(encoding="utf-8"))
    train = [l.strip() for l in (dl / "color_train.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    test = [l.strip() for l in (dl / "color_test.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    label = lambda p: p.split("/")[2]
    ours_train = [p for p in train if label(p) in by_label]
    leaf = {p: pv_leaf_id(p, leaf_map) for p in ours_train}
    train_leaves, val_leaves = leaf_split([(leaf[p], label(p)) for p in ours_train], VAL_FRAC, SEED)
    # Split resmi masih punya foto "X" di train dan "X copy" di test (daun sama): buang dari test supaya tidak bocor.
    ours_test = [p for p in test if label(p) in by_label]
    seen = train_leaves | val_leaves
    leaked = {p for p in ours_test if pv_leaf_id(p, leaf_map) in seen}
    print(f"Foto uji PV yang daunnya juga ada di train/val, dibuang dari test: {len(leaked)}")
    jobs = [(p, "pv_val" if leaf[p] in val_leaves else "pv_train", by_label[label(p)]) for p in ours_train]
    jobs += [(p, "pv_test", by_label[label(p)]) for p in ours_test if p not in leaked]
    others = [p for p in test if label(p) not in by_label]
    jobs += [(p, "ood_pv", None) for p in random.Random(SEED).sample(others, min(OOD_PV_MAX, len(others)))]
    counts = Counter()
    with zipfile.ZipFile(dl / "plantvillage-data.zip") as z:
        names = {n.split("/", 1)[1] if not n.startswith("raw/") else n: n for n in z.namelist()}
        for rel, split, cid in jobs:
            data = z.read(names[rel])
            dest = out / split / cid if cid else out / split
            write(dest, rel.split("/")[-1] if cid else f"{label(rel)}__{rel.split('/')[-1]}", data)
            counts[(split, cid or "-")] += 1
    counts[("pv_test_leak_removed", "-")] = len(leaked)
    return counts


def prepare_pd(dl: Path, out: Path, classes) -> Counter:
    by_folder = {c.plantdoc_folder: c.id for c in classes if c.plantdoc_folder}
    counts, test_files, calib_files = Counter(), [], []
    with zipfile.ZipFile(dl / "plantdoc.zip") as z:
        for n in z.namelist():
            parts = n.split("/")
            if len(parts) != 4 or not parts[3] or parts[1] not in ("train", "test"):
                continue
            data = z.read(n)
            if not valid_image(data):
                counts[("pd_invalid", "-")] += 1
                continue
            cid = by_folder.get(parts[2])
            if cid is None:
                if parts[1] == "test":
                    write(out / "ood_pd", f"{parts[2]}__{parts[3]}", data)
                    counts[("ood_pd", "-")] += 1
                continue
            split = "pd_test" if parts[1] == "test" else "pd_calib"
            path = write(out / split / cid, parts[3], data)
            (test_files if split == "pd_test" else calib_files).append((path, cid))
            counts[(split, cid)] += 1
    kept = set(drop_duplicates([p for p, _ in calib_files], [p for p, _ in test_files]))
    for path, cid in calib_files:
        if path not in kept:
            path.unlink()
            counts[("pd_calib", cid)] -= 1
            counts[("pd_calib_dupe_removed", "-")] += 1
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path(os.environ.get("AIRBLOOM_RAW_DIR", ROOT / "data" / "raw")))
    args = ap.parse_args(argv)
    dl, out = args.root / "downloads", args.root / "disease"
    dl.mkdir(parents=True, exist_ok=True)
    if out.exists():
        print(f"{out} sudah ada; hapus foldernya dulu kalau mau menyusun ulang.")
        return 0
    classes = load_classes(ROOT / "data")
    for name, url in PV_FILES.items():
        download(url, dl / name)
    download(PD_URL, dl / "plantdoc.zip")
    tmp = args.root / "disease.tmp"
    if tmp.exists():
        raise SystemExit(f"Hapus {tmp} (sisa penyusunan yang gagal) lalu jalankan lagi.")
    counts = prepare_pv(dl, tmp, classes) + prepare_pd(dl, tmp, classes)
    tmp.rename(out)
    report = ROOT / "reports" / "disease" / "data_counts.csv"
    report.parent.mkdir(parents=True, exist_ok=True)
    with open(report, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["class_id", *SPLITS])
        for c in classes:
            w.writerow([c.id, *(counts[(s, c.id)] for s in SPLITS)])
        for key in ("ood_pv", "ood_pd", "pd_invalid", "pd_calib_dupe_removed", "pv_test_leak_removed"):
            w.writerow([key, counts[(key, "-")], "", "", "", ""])
    print(report.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
