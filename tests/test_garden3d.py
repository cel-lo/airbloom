import dataclasses
from datetime import date

from airbloom.garden import Entry, GardenPlant
from airbloom.garden3d import plant_status, scene_tiles
from airbloom.kb import Plant, Source

CABAI = Plant("cabai", "Cabai", "Capsicum annuum", (), "sayur_buah", ("pot_balkon",), ("penuh",),
              2, 2, 75, 100, "high", {}, (), True, (Source("x", "https://example.org"),))
GP = GardenPlant(1, "cabai", "Cabai teras", date(2026, 10, 1))
TODAY = date(2026, 12, 18)


def entry(kind, day, note="", month=12):
    return Entry(day, 1, kind, date(2026, month, day), note, None)


def test_sick_photo_check_wins_over_everything():
    es = [entry("siram", 18), entry("cek_foto", 17, "Cek foto: kemungkinan Bercak bakteri (87%)")]
    assert plant_status(CABAI, GP, es, TODAY) == "perlu_dicek"


def test_healthy_or_unsure_photo_check_is_not_flagged():
    for note in ("Cek foto: kemungkinan Sehat (93%)", "Cek foto: belum yakin"):
        assert plant_status(CABAI, GP, [entry("siram", 18), entry("cek_foto", 17, note)], TODAY) == "siap_panen"


def test_old_sick_photo_check_expires_after_14_days():
    es = [entry("siram", 18), entry("cek_foto", 1, "Cek foto: kemungkinan Bercak bakteri (87%)")]
    assert plant_status(CABAI, GP, es, TODAY) == "siap_panen"


def test_overdue_watering_is_haus():
    assert plant_status(CABAI, GP, [entry("siram", 10)], TODAY) == "haus"


def test_young_watered_plant_is_sehat():
    young = dataclasses.replace(GP, started_on=date(2026, 12, 1))
    assert plant_status(CABAI, young, [entry("siram", 18)], TODAY) == "sehat"


def test_scene_tiles_carry_growth_and_unknown_plants():
    young = dataclasses.replace(GP, id=2, started_on=date(2026, 12, 3))  # 15 dari 75 hari
    stranger = GardenPlant(3, "tanaman-hilang", "Misteri", date(2026, 12, 1))
    tiles = scene_tiles([(GP, CABAI, [entry("siram", 18)]), (young, CABAI, []), (stranger, None, [])], TODAY)
    assert [t["id"] for t in tiles] == [1, 2, 3]
    assert tiles[0] == {"id": 1, "nickname": "Cabai teras", "plant_id": "cabai", "name": "Cabai",
                        "group": "sayur_buah", "status": "siap_panen", "growth": 1.0}
    assert tiles[1]["growth"] == 0.35  # tanaman muda tetap kelihatan, tidak nol
    assert tiles[2]["group"] == "lainnya" and tiles[2]["status"] == "sehat"
