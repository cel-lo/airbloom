import dataclasses
from datetime import date

from airbloom.garden import Entry, GardenPlant
from airbloom.kb import Plant, Source
from airbloom.reminders import watering_status

PLANT = Plant("selada", "Selada", "Lactuca sativa", (), "sayur_daun", ("pot_balkon",), ("sedang",),
              2, 1, 40, 25, "low", {}, (), False, (Source("x", "https://example.org"),))
GP = GardenPlant(1, "selada", "Selada", date(2026, 12, 10))


def entry(kind, day):
    return Entry(day, 1, kind, date(2026, 12, day), "", None)


def test_no_interval_returns_none_with_message():
    s = watering_status(dataclasses.replace(PLANT, water_interval_days=None), GP, [], date(2026, 12, 13))
    assert s.next_on is None and s.days_overdue == 0
    assert s.message == "Jadwal siram belum diketahui untuk tanaman ini."


def test_never_watered_counts_from_start():
    s = watering_status(PLANT, GP, [], date(2026, 12, 13))
    assert s.next_on == date(2026, 12, 12) and s.days_overdue == 1


def test_uses_latest_siram_entry():
    s = watering_status(PLANT, GP, [entry("pupuk", 14), entry("siram", 12), entry("siram", 11)], date(2026, 12, 14))
    assert s.next_on == date(2026, 12, 14)


def test_due_today_message():
    s = watering_status(PLANT, GP, [entry("siram", 12)], date(2026, 12, 14))
    assert s.days_overdue == 0 and s.message == "Waktunya menyiram hari ini."


def test_overdue_message():
    s = watering_status(PLANT, GP, [entry("siram", 12)], date(2026, 12, 15))
    assert s.days_overdue == 1 and s.message == "Terlambat 1 hari menyiram."


def test_future_message():
    s = watering_status(PLANT, GP, [entry("siram", 13)], date(2026, 12, 14))
    assert s.message == "Siram berikutnya: 15 Des 2026."
