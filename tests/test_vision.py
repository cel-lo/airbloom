import json
import subprocess
import sys
from pathlib import Path

import torch
from PIL import Image

from airbloom.vision import build_model, eval_transform, train_transform

ROOT = Path(__file__).parent.parent


def test_build_model_output_shape():
    model = build_model(21, pretrained=False).eval()
    with torch.no_grad():
        assert model(torch.zeros(2, 3, 224, 224)).shape == (2, 21)


def test_eval_transform_shape_and_deterministic():
    img = Image.new("RGB", (400, 300), (10, 200, 30))
    a, b = eval_transform()(img), eval_transform()(img)
    assert a.shape == (3, 224, 224)
    assert torch.equal(a, b)


def make_folders(root: Path, splits=("pv_train", "pv_val"), classes=("a", "b"), n=4):
    for s in splits:
        for i, c in enumerate(classes):
            d = root / s / c
            d.mkdir(parents=True)
            for k in range(n):
                Image.new("RGB", (64, 64), (200 * i, 30 * k, 90)).save(d / f"{k}.jpg")


def test_train_smoke(tmp_path):
    make_folders(tmp_path / "data")
    out = tmp_path / "m"
    r = subprocess.run([sys.executable, str(ROOT / "scripts/train_disease.py"), "--data", str(tmp_path / "data"),
                        "--out", str(out), "--epochs-head", "1", "--epochs-full", "1", "--no-pretrained",
                        "--device", "cpu", "--batch", "4", "--workers", "0", "--classes-from-folders",
                        "--report-dir", str(tmp_path / "rep")],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert meta["classes"] == ["a", "b"] and meta["threshold"] is None
    assert (out / "model.pt").is_file()
    assert len((tmp_path / "rep/train_log.csv").read_text(encoding="utf-8").splitlines()) == 3


def test_batches_cover_every_item_once():
    from airbloom.vision import batches

    class Fake:
        def __len__(self):
            return 10

        def __getitem__(self, i):
            return torch.full((1,), float(i)), i

    plain = list(batches(Fake(), 4, False, 3))
    assert [len(y) for _, y in plain] == [4, 4, 2]
    assert torch.cat([y for _, y in plain]).tolist() == list(range(10))
    mixed = torch.cat([y for _, y in batches(Fake(), 4, True, 3, seed=1)]).tolist()
    assert sorted(mixed) == list(range(10)) and mixed != list(range(10))


def test_dataset_applies_exif_orientation(tmp_path):
    from torchvision import transforms
    from airbloom.vision import ImageListDataset
    exif = Image.Exif()
    exif[0x0112] = 6  # diputar 90°: foto HP tegak
    Image.new("RGB", (40, 20), "green").save(tmp_path / "a.jpg", exif=exif)
    x, _ = ImageListDataset([(tmp_path / "a.jpg", 0)], transforms.ToTensor())[0]
    assert tuple(x.shape[1:]) == (40, 20)


def test_strong_train_transform_shape_and_random():
    img = Image.new("RGB", (400, 300), (10, 200, 30))
    img.paste((200, 40, 40), (100, 80, 220, 200))
    t = train_transform(strong=True)
    a, b = t(img), t(img)
    assert a.shape == (3, 224, 224) and not torch.equal(a, b)


def test_train_smoke_with_field_data(tmp_path):
    make_folders(tmp_path / "data", splits=("pv_train", "pv_val", "pd_train", "pd_cal"))
    out = tmp_path / "m"
    r = subprocess.run([sys.executable, str(ROOT / "scripts/train_disease.py"), "--data", str(tmp_path / "data"),
                        "--out", str(out), "--epochs-head", "1", "--epochs-full", "1", "--no-pretrained",
                        "--device", "cpu", "--batch", "4", "--workers", "0", "--classes-from-folders",
                        "--report-dir", str(tmp_path / "rep"), "--aug", "strong", "--extra", "pd_train",
                        "--extra-repeat", "2", "--select-on", "pd_cal"],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr
    assert "train 24 foto" in r.stdout  # 8 PlantVillage + 8 PlantDoc x 2
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert meta["trained_on"] == "plantvillage-color + pd_train x2"
    assert meta["aug"] == "strong" and meta["selected_on"] == "pd_cal"
