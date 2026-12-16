"""Pembagian data tanpa kebocoran: per daun, dan buang duplikat antara kalibrasi dan uji."""
import hashlib
import random
from collections import defaultdict
from pathlib import Path


def leaf_split(rows: list[tuple[str, str]], val_frac: float, seed: int) -> tuple[set[str], set[str]]:
    """rows: (leaf_id, label). Satu daun (semua fotonya) hanya masuk train atau val."""
    leaves_by_label = defaultdict(set)
    for leaf, label in rows:
        leaves_by_label[label].add(leaf)
    rng = random.Random(seed)
    train, val = set(), set()
    for label in sorted(leaves_by_label):
        leaves = sorted(leaves_by_label[label])
        rng.shuffle(leaves)
        k = round(len(leaves) * val_frac)
        val.update(leaves[:k])
        train.update(leaves[k:])
    return train - val, val


def _md5(path: Path) -> str:
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def drop_duplicates(calib: list[Path], test: list[Path]) -> list[Path]:
    test_hashes = {_md5(p) for p in test}
    return [p for p in calib if _md5(p) not in test_hashes]


def pv_leaf_id(rel_path: str, leaf_map: dict[str, list[str]]) -> str:
    """leaf_id PlantVillage, mengikuti aturan skrip resmi dataset di Hugging Face (plant_village.py)."""
    class_name, file_name = rel_path.split("/")[2:4]
    ident = file_name.replace("_final_masked", "")
    if "___" in ident:
        ident = ident.split("___")[-1]
    ident = ident.split("copy")[0]
    for ext in (".jpg", ".JPG", ".png", ".PNG"):
        ident = ident.replace(ext, "")
    ident = ident.strip()
    suggestions = leaf_map.get(ident.lower().strip())
    if not suggestions:
        return f"fallback_{ident}"
    if len(suggestions) == 1:
        return suggestions[0]
    return next((s for s in suggestions if class_name in s), f"fallback_{ident}")
