"""Data untuk kebun 3D di halaman Kebunku: status tiap tanaman dan tata letak kebun (tema, ukuran, posisi)."""
import json
import os
from datetime import date, timedelta
from pathlib import Path

from airbloom.garden import Entry, GardenPlant
from airbloom.kb import Plant
from airbloom.reminders import watering_status

PHOTO_CHECK_VALID = timedelta(days=14)
DEFAULT_GROW_DAYS = 60  # untuk tanaman tanpa data umur panen (tanaman hias, dll.)
MIN_GROWTH = 0.35


def plant_status(plant: Plant | None, gp: GardenPlant, entries: list[Entry], today: date) -> str:
    """Urutan prioritas: perlu_dicek > haus > siap_panen > sehat."""
    checks = [e for e in entries if e.kind == "cek_foto"]
    if checks:
        last = max(checks, key=lambda e: (e.on, e.id))
        note = last.note.lower()
        if today - last.on <= PHOTO_CHECK_VALID and "kemungkinan" in note and "sehat" not in note:
            return "perlu_dicek"
    if plant is None:
        return "sehat"
    if watering_status(plant, gp, entries, today).days_overdue:
        return "haus"
    if plant.days_to_harvest and (today - gp.started_on).days >= plant.days_to_harvest:
        return "siap_panen"
    return "sehat"


def growth(plant: Plant | None, gp: GardenPlant, today: date) -> float:
    days = (plant.days_to_harvest if plant and plant.days_to_harvest else DEFAULT_GROW_DAYS)
    return round(min(1.0, max(MIN_GROWTH, (today - gp.started_on).days / days)), 2)


def scene_tiles(items: list[tuple[GardenPlant, Plant | None, list[Entry]]], today: date) -> list[dict]:
    return [{"id": gp.id, "nickname": gp.nickname, "plant_id": gp.plant_id,
             "name": plant.local_name if plant else gp.plant_id,
             "group": plant.group if plant else "lainnya",
             "status": plant_status(plant, gp, entries, today), "growth": growth(plant, gp, today)}
            for gp, plant, entries in items]


# ---------- Tata letak kebun ----------
# cells: "kolom,baris" -> id tanaman (int) atau nama hiasan (str). Petak tanpa isi = bedeng kosong.
THEMES = {  # hiasan tiap tema; urutan = urutan template di pojok-pojok kebun
    "taman": ("kolam", "bangku", "bambu", "pohon"),
    "teras": ("rak", "meja", "peti", "pohon"),
    "jepang": ("kuil", "kolam", "sakura", "torii", "aula", "rumah", "zen", "lentera", "matsu", "bambu"),
}
DECOR = {d for ds in THEMES.values() for d in ds}
TIMES = ("auto", "siang", "malam")
MAX_SIDE = 12  # batas pengaman; tombol perluas di layar berhenti di 6
LAYOUT_FILE = "kebun3d.json"


def _template(theme: str, cols: int, rows: int, taken: set[str]) -> dict[str, str]:
    corners = [(0, 0), (cols - 1, rows - 1), (cols - 1, 0), (0, rows - 1)]
    n = min(len(THEMES[theme]), max(1, cols * rows // 3))
    out = {}
    for kind, (c, r) in zip(THEMES[theme][:n], corners):
        key = f"{c},{r}"
        if key not in taken and key not in out:
            out[key] = kind
    return out


def new_layout(theme: str = "taman") -> dict:
    return {"theme": theme, "time": "auto", "cols": 2, "rows": 2, "cells": _template(theme, 2, 2, set())}


def _place(lay: dict, plant_ids: list[int]) -> dict:
    """Tanaman yang belum punya petak masuk ke bedeng kosong; kalau penuh, kebun melebar."""
    placed = {v for v in lay["cells"].values() if isinstance(v, int)}
    for pid in plant_ids:
        if pid in placed:
            continue
        while True:
            free = [f"{c},{r}" for r in range(lay["rows"]) for c in range(lay["cols"]) if f"{c},{r}" not in lay["cells"]]
            if free:
                lay["cells"][free[0]] = pid
                break
            if lay["cols"] <= lay["rows"]:
                lay["cols"] += 1
            else:
                lay["rows"] += 1
    return lay


def _clean(raw, plant_ids: list[int], old: dict) -> dict:
    """Data dari peramban tidak dipercaya: nilai yang tidak sah diganti nilai lama atau dibuang."""
    raw = raw if isinstance(raw, dict) else {}
    pick = lambda k, ok: raw.get(k) if ok(raw.get(k)) else old[k]  # noqa: E731
    side = lambda v: type(v) is int and 1 <= v <= MAX_SIDE  # noqa: E731
    lay = {"theme": pick("theme", lambda v: v in THEMES), "time": pick("time", lambda v: v in TIMES),
           "cols": pick("cols", side), "rows": pick("rows", side), "cells": {}}
    cells = raw.get("cells") if isinstance(raw.get("cells"), dict) else old["cells"]
    seen = set()
    for key, v in cells.items():
        try:
            c, r = (int(x) for x in str(key).split(","))
        except ValueError:
            continue
        if not (0 <= c < lay["cols"] and 0 <= r < lay["rows"]):
            continue
        if type(v) is int and v in plant_ids and v not in seen:
            seen.add(v)
        elif not (isinstance(v, str) and v in DECOR):
            continue
        lay["cells"][f"{c},{r}"] = v
    if lay["theme"] != old["theme"]:  # ganti tema = pakai template hiasan tema baru, tanaman tetap
        lay["cells"] = {k: v for k, v in lay["cells"].items() if isinstance(v, int)}
        lay["cells"].update(_template(lay["theme"], lay["cols"], lay["rows"], set(lay["cells"])))
    return _place(lay, plant_ids)


def _read(root: Path) -> dict:
    try:
        raw = json.loads((Path(root) / LAYOUT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return new_layout()
    if not isinstance(raw, dict):
        return new_layout()
    cells = raw.get("cells") if isinstance(raw.get("cells"), dict) else {}
    theme = raw.get("theme") if raw.get("theme") in THEMES else "taman"
    return _clean(raw, [v for v in cells.values() if type(v) is int], {**new_layout(theme), "cells": {}})


def _write(root: Path, lay: dict) -> None:
    path = Path(root) / LAYOUT_FILE
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(lay, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def load_layout(root: Path, plant_ids: list[int]) -> dict:
    old = _read(root)
    lay = _clean(old, plant_ids, old)
    _write(root, lay)
    return lay


def update_layout(root: Path, raw, plant_ids: list[int]) -> dict:
    old = load_layout(root, plant_ids)
    lay = _clean(raw, plant_ids, old)
    _write(root, lay)
    return lay
