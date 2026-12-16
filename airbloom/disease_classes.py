"""Daftar kelas penyakit daun yang dikenali model, beserta penjelasan dan sumbernya."""
import json
from dataclasses import dataclass
from pathlib import Path

from airbloom.kb import Source

_TEXT_FIELDS = ("id", "plant_id", "name", "pv_label", "summary")


@dataclass(frozen=True)
class DiseaseClass:
    id: str
    plant_id: str
    name: str
    healthy: bool
    pv_label: str
    plantdoc_folder: str | None
    summary: str
    actions: tuple[str, ...]
    sources: tuple[Source, ...]


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _sources_ok(v):
    return isinstance(v, list) and all(isinstance(s, dict) and _text(s.get("title"))
                                       and isinstance(s.get("url"), str) and s["url"].startswith("http")
                                       for s in v)


def validate_classes(raw, plants: dict[str, dict]) -> list[str]:
    """plants: id -> data tanaman mentah dari plants.json."""
    if not isinstance(raw, list):
        return ["classes.json harus berisi daftar kelas."]
    problems, ids, labels, healthy_for = [], set(), set(), set()
    for item in raw:
        if not isinstance(item, dict):
            problems.append("ada entri kelas yang bukan objek.")
            continue
        cid = item.get("id") if _text(item.get("id")) else repr(item.get("id"))
        problems += [f"kelas {cid}: {k} wajib diisi." for k in _TEXT_FIELDS if not _text(item.get(k))]
        pid = item.get("plant_id")
        plant = plants.get(pid) if isinstance(pid, str) else None
        if plant is None:
            problems.append(f"kelas {cid}: tanaman {pid!r} tidak ada di katalog.")
        elif plant.get("supported_by_disease_model") is not True:
            problems.append(f"kelas {cid}: tanaman {pid} tidak ditandai supported_by_disease_model.")
        if not isinstance(item.get("healthy"), bool):
            problems.append(f"kelas {cid}: healthy harus true/false.")
        elif item["healthy"]:
            healthy_for.add(pid)
        folder = item.get("plantdoc_folder")
        if folder is not None and not _text(folder):
            problems.append(f"kelas {cid}: plantdoc_folder harus teks atau null.")
        actions = item.get("actions")
        if not (isinstance(actions, list) and all(_text(a) for a in actions)):
            problems.append(f"kelas {cid}: actions harus daftar teks.")
        if not _sources_ok(item.get("sources")):
            problems.append(f"kelas {cid}: sources harus daftar {{title, url}}.")
        elif item.get("healthy") is False and not item["sources"]:
            problems.append(f"kelas {cid}: penyakit wajib punya Sumber.")
        if cid in ids:
            problems.append(f"kelas {cid}: id ganda.")
        ids.add(cid)
        label = item.get("pv_label")
        if isinstance(label, str) and label in labels:
            problems.append(f"kelas {cid}: pv_label ganda ({label}).")
        labels.add(label)
    for pid, plant in plants.items():
        if plant.get("supported_by_disease_model") is True and pid not in healthy_for:
            problems.append(f"tanaman {pid}: belum punya kelas sehat.")
    return problems


def load_classes(data_dir: Path) -> list[DiseaseClass]:
    raw = json.loads((Path(data_dir) / "disease" / "classes.json").read_text(encoding="utf-8"))
    classes = [DiseaseClass(r["id"], r["plant_id"], r["name"], r["healthy"], r["pv_label"],
                            r.get("plantdoc_folder"), r["summary"], tuple(r["actions"]),
                            tuple(Source(s["title"], s["url"]) for s in r["sources"]))
               for r in raw]
    return sorted(classes, key=lambda c: c.id)
