"""Skema dan validasi data tanaman."""
import re
from dataclasses import dataclass

GROUPS = {"sayur_daun": "Sayur daun", "sayur_buah": "Sayur buah", "umbi": "Umbi",
          "herba": "Herba & bumbu", "buah": "Buah", "hias": "Tanaman hias"}
LOCATIONS = {"pot_balkon": "Pot di balkon/teras", "pekarangan": "Pekarangan",
             "dalam_ruang": "Dalam ruangan dekat jendela"}
LIGHTS = {"rendah": "Teduh", "sedang": "Terang tidak langsung", "tinggi": "Matahari langsung"}
LEVELS = ("low", "medium", "high", "unknown")
SEASONS = ("hujan", "kemarau")
_SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


@dataclass(frozen=True)
class Source:
    title: str
    url: str


@dataclass(frozen=True)
class Plant:
    id: str
    local_name: str
    scientific_name: str
    aliases: tuple[str, ...]
    group: str
    locations: tuple[str, ...]
    lights: tuple[str, ...]
    water_interval_days: int | None
    difficulty: int | None
    days_to_harvest: int | None
    mature_size_cm: int | None
    heat_tolerance: str
    season_notes: dict[str, str]
    common_problems: tuple[str, ...]
    supported_by_disease_model: bool
    sources: tuple[Source, ...]


def _is_text(v):
    return isinstance(v, str) and v.strip() != ""


def _opt_pos_int(v):
    return v is None or (isinstance(v, int) and not isinstance(v, bool) and v > 0)


def _subset(values, allowed):
    return isinstance(values, list) and values and all(isinstance(v, str) and v in allowed for v in values)


def validate_plant(raw: dict) -> list[str]:
    errors = []
    pid = raw.get("id")
    if not (isinstance(pid, str) and _SLUG.match(pid)):
        errors.append(f"id {pid!r} harus huruf kecil dan tanda hubung, misalnya 'cabai-rawit'.")
    for key in ("local_name", "scientific_name"):
        if not _is_text(raw.get(key)):
            errors.append(f"{key} wajib diisi.")
    aliases = raw.get("aliases", [])
    if not (isinstance(aliases, list) and all(_is_text(a) for a in aliases)):
        errors.append("aliases harus daftar teks.")
    if not (isinstance(raw.get("group"), str) and raw["group"] in GROUPS):
        errors.append(f"kelompok {raw.get('group')!r} tidak dikenal.")
    if not _subset(raw.get("locations"), LOCATIONS):
        errors.append(f"tempat {raw.get('locations')!r} tidak valid.")
    if not _subset(raw.get("lights"), LIGHTS):
        errors.append(f"cahaya {raw.get('lights')!r} tidak valid.")
    for key in ("water_interval_days", "days_to_harvest", "mature_size_cm"):
        if not _opt_pos_int(raw.get(key)):
            errors.append(f"{key} harus bilangan bulat positif atau null.")
    if raw.get("difficulty") not in (None, 1, 2, 3) or isinstance(raw.get("difficulty"), bool):
        errors.append("tingkat kesulitan harus 1, 2, 3, atau null jika belum diketahui.")
    if not (isinstance(raw.get("heat_tolerance"), str) and raw["heat_tolerance"] in LEVELS):
        errors.append(f"heat_tolerance harus salah satu dari {LEVELS}.")
    notes = raw.get("season_notes", {})
    if not (isinstance(notes, dict) and set(notes) <= set(SEASONS) and all(_is_text(v) for v in notes.values())):
        errors.append("season_notes hanya boleh berisi kunci 'hujan' dan 'kemarau' dengan teks.")
    problems = raw.get("common_problems", [])
    if not (isinstance(problems, list) and all(_is_text(p) for p in problems)):
        errors.append("common_problems harus daftar teks.")
    if not isinstance(raw.get("supported_by_disease_model"), bool):
        errors.append("supported_by_disease_model harus true/false.")
    sources = raw.get("sources")
    if not (isinstance(sources, list) and sources and all(
            isinstance(s, dict) and _is_text(s.get("title")) and str(s.get("url", "")).startswith("http")
            for s in sources)):
        errors.append("minimal satu sumber (judul dan url http) wajib ada.")
    return errors


def parse_plant(raw: dict) -> Plant:
    errors = validate_plant(raw)
    if errors:
        raise ValueError(f"Tanaman {raw.get('id')!r}: " + " ".join(errors))
    return Plant(
        id=raw["id"], local_name=raw["local_name"], scientific_name=raw["scientific_name"],
        aliases=tuple(raw.get("aliases", [])), group=raw["group"],
        locations=tuple(raw["locations"]), lights=tuple(raw["lights"]),
        water_interval_days=raw.get("water_interval_days"), difficulty=raw.get("difficulty"),
        days_to_harvest=raw.get("days_to_harvest"), mature_size_cm=raw.get("mature_size_cm"),
        heat_tolerance=raw["heat_tolerance"], season_notes=dict(raw.get("season_notes", {})),
        common_problems=tuple(raw.get("common_problems", [])),
        supported_by_disease_model=raw["supported_by_disease_model"],
        sources=tuple(Source(s["title"], s["url"]) for s in raw["sources"]),
    )
