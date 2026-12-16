import json

import numpy as np
import pytest
import torch
from PIL import Image

from airbloom.disease import DiseaseModel, ModelNotReady, masked_probs, score
from airbloom.disease_classes import DiseaseClass
from airbloom.vision import build_model


def dc(cid, plant, healthy=False):
    return DiseaseClass(cid, plant, cid.title(), healthy, cid, None, "ringkas", (), ())


CLASSES = [dc("cabai-bercak", "cabai"), dc("cabai-sehat", "cabai", True),
           dc("tomat-a", "tomat"), dc("tomat-b", "tomat"), dc("tomat-c", "tomat"), dc("tomat-sehat", "tomat", True)]


class FakeModel(DiseaseModel):
    def __init__(self, logits, threshold=0.5):
        super().__init__(None, CLASSES, threshold)
        self._logits = np.asarray(logits, dtype=float)

    def logits(self, img):
        return self._logits


def save_model(path, classes, meta_classes=None, threshold=None):
    path.mkdir(parents=True, exist_ok=True)
    torch.save(build_model(len(classes), pretrained=False).state_dict(), path / "model.pt")
    meta = {"classes": meta_classes or [c.id for c in classes], "threshold": threshold}
    (path / "meta.json").write_text(json.dumps(meta), encoding="utf-8")


IMG = Image.new("RGB", (300, 300), "green")


def test_masked_probs_sum_to_one_and_zero_outside():
    p = masked_probs(np.array([5.0, 1.0, 2.0, 100.0]), [0, 2])
    assert p.sum() == pytest.approx(1.0)
    assert p[1] == 0 and p[3] == 0 and p[0] > p[2]


def test_diagnose_unsupported_plant():
    d = FakeModel([0] * 6).diagnose(IMG, "selada")
    assert d.status == "unsupported" and d.top == () and "belum bisa dicek" in d.message


def test_diagnose_ok_top3_only_from_plant():
    d = FakeModel([60.0, 0.0, 50.0, 40.0, 30.0, 0.0]).diagnose(IMG, "cabai")
    assert d.status == "ok"
    assert [c.id for c, _ in d.top] == ["cabai-bercak", "cabai-sehat"]
    assert sum(p for _, p in d.top) == pytest.approx(1.0)
    assert d.message == "Kemungkinan besar: Cabai-Bercak."


def test_diagnose_healthy_message_and_top3_limit():
    d = FakeModel([0, 0, 1, 1, 1, 9]).diagnose(IMG, "tomat")
    assert len(d.top) == 3 and d.top[0][0].id == "tomat-sehat" and d.message == "Daun tampak sehat."


def test_diagnose_uncertain_below_threshold():
    d = FakeModel([0, 0, 1.0, 1.0, 1.0, 1.0], threshold=0.5).diagnose(IMG, "tomat")
    assert d.status == "uncertain" and len(d.top) == 3 and "Belum yakin" in d.message


def test_load_rejects_class_mismatch(tmp_path):
    save_model(tmp_path, CLASSES, meta_classes=[c.id for c in reversed(CLASSES)])
    with pytest.raises(ValueError, match="tidak cocok"):
        DiseaseModel.load(tmp_path, CLASSES)


def test_load_missing_files_raises_model_not_ready(tmp_path):
    with pytest.raises(ModelNotReady):
        DiseaseModel.load(tmp_path / "kosong", CLASSES)


def test_load_uses_threshold_from_meta(tmp_path):
    save_model(tmp_path, CLASSES, threshold=0.73)
    assert DiseaseModel.load(tmp_path, CLASSES).threshold == 0.73


def test_preprocess_handles_rgba_gray_tiny(tmp_path):
    save_model(tmp_path, CLASSES)
    m = DiseaseModel.load(tmp_path, CLASSES)
    for img in (Image.new("RGBA", (300, 300)), Image.new("L", (300, 300)), Image.new("RGB", (10, 10))):
        assert m.logits(img).shape == (len(CLASSES),)
    assert m.diagnose(Image.new("RGB", (10, 10)), "tomat").status in ("ok", "uncertain")


def test_score_confidence_uses_all_classes_not_plant_count():
    # Daun yang jelas mirip tomat, diperiksa sebagai cabai (2 kelas): peluang dalam cabai >= 0.5,
    # tapi keyakinan dihitung atas semua kelas sehingga rendah.
    logits = np.array([0.0, 0.0, 10.0, 9.0, 8.0, 7.0])
    pred, conf = score(logits, [0, 1])
    assert pred in (0, 1) and conf < 0.01


def test_two_class_plant_can_be_uncertain():
    d = FakeModel([0.0, 0.0, 10.0, 9.0, 8.0, 7.0], threshold=0.5).diagnose(IMG, "cabai")
    assert d.status == "uncertain"
    assert sum(p for _, p in d.top) == pytest.approx(1.0)
