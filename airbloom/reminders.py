"""Pengingat siram berbasis aturan (bukan AI)."""
from dataclasses import dataclass
from datetime import date, timedelta

from airbloom.garden import Entry, GardenPlant
from airbloom.kb import Plant

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des")


def format_date(d: date) -> str:
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}"


@dataclass(frozen=True)
class WateringStatus:
    next_on: date | None
    days_overdue: int
    message: str


def watering_status(plant: Plant, gp: GardenPlant, entries: list[Entry], today: date) -> WateringStatus:
    if plant.water_interval_days is None:
        return WateringStatus(None, 0, "Jadwal siram belum diketahui untuk tanaman ini.")
    last = max((e.on for e in entries if e.kind == "siram"), default=gp.started_on)
    next_on = last + timedelta(days=plant.water_interval_days)
    overdue = max(0, (today - next_on).days)
    if overdue:
        message = f"Terlambat {overdue} hari menyiram."
    elif next_on == today:
        message = "Waktunya menyiram hari ini."
    else:
        message = f"Siram berikutnya: {format_date(next_on)}."
    return WateringStatus(next_on, overdue, message)
