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


def dhash(path: Path, size: int = 8) -> int:
    """Difference hash 64-bit: tahan resize dan kompresi ulang, jadi bisa menemukan salinan foto yang sama."""
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        g = ImageOps.exif_transpose(im).convert("L").resize((size + 1, size), Image.Resampling.LANCZOS)
    px = g.tobytes()  # mode L: satu byte per piksel, baris demi baris
    bits = 0
    for r in range(size):
        for c in range(size):
            bits = (bits << 1) | (px[r * (size + 1) + c] > px[r * (size + 1) + c + 1])
    return bits


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def split_plantdoc(items: list[tuple[Path, str]], test: list[Path], cal_frac: float, seed: int,
                   max_dist: int = 6) -> tuple[list, list, list]:
    """Bagi PlantDoc train menjadi (latih, kalibrasi, dibuang). Foto yang mirip foto uji dibuang; foto yang saling
    mirip selalu masuk sisi yang sama. Pembagian per label, deterministik."""
    test_h = [dhash(p) for p in test]
    kept, dropped = [], []
    for path, label in items:
        h = dhash(path)
        if any(hamming(h, t) <= max_dist for t in test_h):
            dropped.append(path)
        else:
            kept.append((path, label, h))
    parent = list(range(len(kept)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(kept)):  # shortcut: O(n^2), cukup untuk ~1.500 foto PlantDoc
        for j in range(i + 1, len(kept)):
            if hamming(kept[i][2], kept[j][2]) <= max_dist:
                parent[root(j)] = root(i)
    rng, side = random.Random(seed), {}
    by_label = defaultdict(list)
    for i, (_, label, _) in enumerate(kept):
        if root(i) not in by_label[label]:
            by_label[label].append(root(i))
    for label in sorted(by_label):
        groups = [g for g in by_label[label] if g not in side]
        rng.shuffle(groups)
        k = round(len(groups) * cal_frac)
        side.update({g: "cal" for g in groups[:k]} | {g: "train" for g in groups[k:]})
    train = [(p, label) for i, (p, label, _) in enumerate(kept) if side[root(i)] == "train"]
    cal = [(p, label) for i, (p, label, _) in enumerate(kept) if side[root(i)] == "cal"]
    return train, cal, dropped
