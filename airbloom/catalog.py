"""Katalog tanaman: memuat data, panduan bersumber, pencarian, dan pemeriksa data."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

from airbloom.disease_classes import validate_classes
from airbloom.kb import Plant, Source, parse_plant, validate_plant

REQUIRED_SECTIONS = ("Menanam", "Menyiram", "Memupuk", "Masalah umum")
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")


@dataclass(frozen=True)
class GuideSection:
    title: str
    text: str
    sources: tuple[Source, ...]


@dataclass(frozen=True)
class Guide:
    plant_id: str
    sections: tuple[GuideSection, ...]


def parse_guide(plant_id: str, text: str) -> Guide:
    sections = []
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        title, _, body = block.partition("\n")
        lines = body.strip().splitlines()
        sources = ()
        if lines and lines[-1].startswith("Sumber:"):
            sources = tuple(Source(t, u) for t, u in _LINK.findall(lines.pop()))
        sections.append(GuideSection(title.strip(), "\n".join(lines).strip(), sources))
    return Guide(plant_id, tuple(sections))


def _matches(plant: Plant, needle: str) -> bool:
    return any(needle in name.casefold() for name in (plant.local_name, plant.scientific_name, *plant.aliases))


class Catalog:
    def __init__(self, plants: list[Plant], guides_dir: Path):
        self.plants = tuple(sorted(plants, key=lambda p: p.local_name.casefold()))
        self._by_id = {p.id: p for p in self.plants}
        self._guides_dir = guides_dir

    @classmethod
    def load(cls, data_dir: Path) -> "Catalog":
        raw = json.loads((Path(data_dir) / "plants.json").read_text(encoding="utf-8"))
        return cls([parse_plant(r) for r in raw], Path(data_dir) / "guides")

    def get(self, plant_id: str) -> Plant | None:
        return self._by_id.get(plant_id)

    def guide(self, plant_id: str) -> Guide:
        text = (self._guides_dir / f"{plant_id}.md").read_text(encoding="utf-8")
        return parse_guide(plant_id, text)

    def search(self, text: str = "", group: str | None = None,
               location: str | None = None, light: str | None = None) -> list[Plant]:
        needle = text.strip().casefold()
        return [p for p in self.plants
                if (not needle or _matches(p, needle))
                and (group is None or p.group == group)
                and (location is None or location in p.locations)
                and (light is None or light in p.lights)]


def check_data(data_dir: Path) -> list[str]:
    data_dir = Path(data_dir)
    try:
        raw = json.loads((data_dir / "plants.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return [f"plants.json tidak bisa dibaca: {e}"]
    if not isinstance(raw, list):
        return ["plants.json harus berisi daftar tanaman."]
    problems, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            problems.append("ada entri yang bukan objek tanaman.")
            continue
        pid = item.get("id") if isinstance(item.get("id"), str) else repr(item.get("id"))
        problems += [f"{pid}: {e}" for e in validate_plant(item)]
        if pid in seen:
            problems.append(f"{pid}: id ganda.")
        seen.add(pid)
        guide_path = data_dir / "guides" / f"{pid}.md"
        if not guide_path.is_file():
            problems.append(f"{pid}: panduan {guide_path.name} tidak ditemukan.")
            continue
        try:
            guide = parse_guide(pid, guide_path.read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            problems.append(f"{pid}: panduan {guide_path.name} harus disimpan sebagai UTF-8.")
            continue
        titles = [s.title for s in guide.sections]
        problems += [f"{pid}: bagian '{t}' tidak ada di panduan." for t in REQUIRED_SECTIONS if t not in titles]
        problems += [f"{pid}: bagian '{s.title}' tidak punya baris Sumber." for s in guide.sections if not s.sources]
        problems += [f"{pid}: bagian '{s.title}' kosong." for s in guide.sections if not s.text]
    classes_path = data_dir / "disease" / "classes.json"
    if classes_path.is_file():  # opsional: katalog tanpa model penyakit tetap sah
        try:
            raw_classes = json.loads(classes_path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            return problems + [f"disease/classes.json tidak bisa dibaca: {e}"]
        plants = {p["id"]: p for p in raw if isinstance(p, dict) and isinstance(p.get("id"), str)}
        problems += validate_classes(raw_classes, plants)
    return problems
