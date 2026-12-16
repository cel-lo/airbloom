"""Cek foto daun: prediksi dibatasi pada kelas milik jenis tanaman, dengan penolakan saat tidak yakin."""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
from PIL import Image, ImageOps

from airbloom.disease_classes import DiseaseClass

DEFAULT_THRESHOLD = 0.5
MSG_UNSUPPORTED = "Jenis tanaman ini belum bisa dicek otomatis. Tanyakan ke master tanaman."
MSG_UNCERTAIN = ("Belum yakin dari foto ini. Coba foto ulang daun yang bergejala dari dekat dengan cahaya terang, "
                 "atau tanyakan ke penyuluh.")
MSG_HEALTHY = "Daun tampak sehat."


class ModelNotReady(Exception):
    pass


@dataclass(frozen=True)
class Diagnosis:
    status: Literal["ok", "uncertain", "unsupported"]
    top: tuple[tuple[DiseaseClass, float], ...]
    message: str


def masked_probs(logits: np.ndarray, allowed: list[int]) -> np.ndarray:
    out = np.zeros(len(logits), dtype=np.float64)
    z = np.asarray(logits, dtype=np.float64)[allowed]
    e = np.exp(z - z.max())
    out[allowed] = e / e.sum()
    return out


def score(logits: np.ndarray, allowed: list[int]) -> tuple[int, float]:
    """Kelas terbaik di antara kelas tanaman, dan keyakinannya atas SEMUA kelas.
    Keyakinan tidak dihitung ulang di dalam kelas tanaman: tanaman dengan 2 kelas tidak otomatis >= 50%,
    jadi foto yang tidak mirip daun tanaman itu tetap bisa ditolak."""
    full = masked_probs(logits, list(range(len(logits))))
    best = max(allowed, key=lambda i: full[i])
    return best, float(full[best])


class DiseaseModel:
    def __init__(self, model, classes: list[DiseaseClass], threshold: float | None):
        self.model = model
        self.classes = classes
        self.threshold = DEFAULT_THRESHOLD if threshold is None else threshold
        self._transform = None

    @classmethod
    def load(cls, model_dir: Path, classes: list[DiseaseClass]) -> "DiseaseModel":
        model_dir = Path(model_dir)
        if not ((model_dir / "model.pt").is_file() and (model_dir / "meta.json").is_file()):
            raise ModelNotReady(f"model belum ada di {model_dir}")
        meta = json.loads((model_dir / "meta.json").read_text(encoding="utf-8"))
        if meta.get("classes") != [c.id for c in classes]:
            raise ValueError("Daftar kelas model tidak cocok dengan data/disease/classes.json. Latih ulang model.")
        import torch
        from airbloom.vision import build_model
        model = build_model(len(classes), pretrained=False)
        model.load_state_dict(torch.load(model_dir / "model.pt", map_location="cpu", weights_only=True))
        return cls(model.eval(), classes, meta.get("threshold"))

    def logits(self, img: Image.Image) -> np.ndarray:
        import torch
        from airbloom.vision import eval_transform
        if self._transform is None:
            self._transform = eval_transform()
        x = self._transform(ImageOps.exif_transpose(img).convert("RGB")).unsqueeze(0)
        with torch.no_grad():
            return self.model(x)[0].float().numpy()

    def allowed(self, plant_id: str) -> list[int]:
        return [i for i, c in enumerate(self.classes) if c.plant_id == plant_id]

    def diagnose(self, img: Image.Image, plant_id: str) -> Diagnosis:
        allowed = self.allowed(plant_id)
        if not allowed:
            return Diagnosis("unsupported", (), MSG_UNSUPPORTED)
        logits = self.logits(img)
        probs = masked_probs(logits, allowed)
        order = sorted(allowed, key=lambda i: -probs[i])[:3]
        top = tuple((self.classes[i], float(probs[i])) for i in order)
        best = top[0][0]
        if score(logits, allowed)[1] < self.threshold:
            return Diagnosis("uncertain", top, MSG_UNCERTAIN)
        return Diagnosis("ok", top, MSG_HEALTHY if best.healthy else f"Kemungkinan besar: {best.name}.")
