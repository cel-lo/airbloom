import random

from PIL import Image, ImageDraw

from airbloom.disease_data import dhash, drop_duplicates, hamming, leaf_split, split_plantdoc


def rows_two_labels():
    rows = []
    for label in ("a", "b"):
        for leaf in range(50):
            rows += [(f"{label}{leaf}", label)] * (3 if leaf % 7 == 0 else 1)
    return rows


def test_leaf_split_no_leaf_on_both_sides():
    rows = [(f"L{i % 40}", "x") for i in range(100)]
    train, val = leaf_split(rows, 0.2, seed=42)
    assert train.isdisjoint(val)
    assert train | val == {f"L{i}" for i in range(40)}


def test_leaf_split_fraction_per_label():
    train, val = leaf_split(rows_two_labels(), 0.2, seed=42)
    for label in ("a", "b"):
        n = sum(1 for leaf in val if leaf.startswith(label))
        assert 9 <= n <= 11


def test_leaf_split_deterministic():
    assert leaf_split(rows_two_labels(), 0.2, seed=1) == leaf_split(rows_two_labels(), 0.2, seed=1)


def test_drop_duplicates_removes_calib_copies_of_test(tmp_path):
    def f(name, data):
        p = tmp_path / name
        p.write_bytes(data)
        return p
    test = [f("t1.jpg", b"same"), f("t2.jpg", b"other")]
    calib = [f("c1.jpg", b"same"), f("c2.jpg", b"unique")]
    assert drop_duplicates(calib, test) == [calib[1]]


def test_pv_leaf_id_matches_official_rules():
    from airbloom.disease_data import pv_leaf_id
    leaf_map = {"rs_early.b 7557": ["Potato___Early_blight:::115.0"],
                "mary_hl 1": ["Raspberry___healthy:::1.0", "Tomato___healthy:::9.0"]}
    assert pv_leaf_id("raw/color/Potato___Early_blight/ab-12___RS_Early.B 7557.JPG", leaf_map) \
        == "Potato___Early_blight:::115.0"
    assert pv_leaf_id("raw/color/Tomato___healthy/x___Mary_HL 1 copy.jpg", leaf_map) == "Tomato___healthy:::9.0"
    assert pv_leaf_id("raw/color/Tomato___healthy/x___Unknown 5.JPG", leaf_map) == "fallback_Unknown 5"


def blocks(path, seed, size=(240, 200)):
    """Gambar berpola blok acak: struktur kasarnya bertahan saat di-resize/dikompres, seperti foto asli."""
    rng = random.Random(seed)
    im = Image.new("RGB", size, tuple(rng.randrange(256) for _ in range(3)))
    d = ImageDraw.Draw(im)
    for _ in range(8):
        x, y = rng.randrange(size[0]), rng.randrange(size[1])
        d.rectangle([x, y, x + rng.randrange(30, 120), y + rng.randrange(30, 120)],
                    fill=tuple(rng.randrange(256) for _ in range(3)))
    im.save(path, quality=90)
    return path


def resized_copy(src, dst, scale=0.6):
    with Image.open(src) as im:
        im.resize((int(im.width * scale), int(im.height * scale))).save(dst, quality=70)
    return dst


def test_dhash_sees_resized_copy_as_near_and_other_image_as_far(tmp_path):
    a = blocks(tmp_path / "a.jpg", 1)
    b = resized_copy(a, tmp_path / "b.jpg")
    c = blocks(tmp_path / "c.jpg", 2)
    assert hamming(dhash(a), dhash(b)) <= 6
    assert hamming(dhash(a), dhash(c)) > 12


def test_split_plantdoc_drops_near_test_and_keeps_groups_together(tmp_path):
    test = [blocks(tmp_path / "t0.jpg", 100)]
    items = [(resized_copy(test[0], tmp_path / "leak.jpg"), "x")]  # salinan foto uji: harus dibuang
    for i in range(20):
        src = blocks(tmp_path / f"x{i}.jpg", i)
        items.append((src, "x"))
        if i < 5:
            items.append((resized_copy(src, tmp_path / f"x{i}_copy.jpg"), "x"))
    train, cal, dropped = split_plantdoc(items, test, cal_frac=0.25, seed=42)
    assert dropped == [tmp_path / "leak.jpg"]
    side = {p: "train" for p, _ in train} | {p: "cal" for p, _ in cal}
    for i in range(5):
        assert side[tmp_path / f"x{i}.jpg"] == side[tmp_path / f"x{i}_copy.jpg"]
    assert len(train) + len(cal) == 25 and 3 <= len({p for p, _ in cal if "_copy" not in p.name}) <= 7
    assert split_plantdoc(items, test, cal_frac=0.25, seed=42) == (train, cal, dropped)


def test_split_plantdoc_script_writes_folders_and_report(tmp_path):
    import json
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
    import split_plantdoc
    data = tmp_path / "disease"
    for split, n in (("pd_calib", 8), ("pd_test", 1)):
        (data / split / "x").mkdir(parents=True)
        for i in range(n):
            blocks(data / split / "x" / f"{split}{i}.jpg", 1000 + i + (50 if split == "pd_test" else 0))
    assert split_plantdoc.main(["--data", str(data), "--report", str(tmp_path / "r.json")]) == 0
    r = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert r["pd_train"]["x"] + r["pd_cal"]["x"] == 8 and r["pd_cal"]["x"] == 2
    assert len(list((data / "pd_train" / "x").iterdir())) == r["pd_train"]["x"]
    assert len(list((data / "pd_calib" / "x").iterdir())) == 8  # sumber tidak berubah
