"""Data untuk kebun 3D di halaman Kebunku: satu petak per tanaman, dengan status dan tingkat tumbuh."""
from datetime import date, timedelta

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
