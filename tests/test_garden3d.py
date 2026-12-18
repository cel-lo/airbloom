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


# ---------- Tata letak kebun (tema, ukuran, posisi) ----------
from airbloom.garden3d import THEMES, load_layout, new_layout, update_layout  # noqa: E402


def plants_in(lay):
    return sorted(v for v in lay["cells"].values() if isinstance(v, int))


def test_new_garden_is_2x2_with_one_template_decor_and_empty_beds():
    lay = new_layout("jepang")
    assert (lay["cols"], lay["rows"], lay["theme"], lay["time"]) == (2, 2, "jepang", "auto")
    assert list(lay["cells"].values()) == [THEMES["jepang"][0]]


def test_plants_fill_empty_beds_then_the_garden_grows(tmp_path):
    lay = load_layout(tmp_path, list(range(1, 10)))
    assert plants_in(lay) == list(range(1, 10))
    assert lay["cols"] * lay["rows"] >= 10  # 9 tanaman + 1 hiasan
    assert plants_in(load_layout(tmp_path, [2, 5])) == [2, 5]  # tanaman yang dihapus ikut hilang dari kebun


def test_saved_arrangement_is_kept(tmp_path):
    lay = load_layout(tmp_path, [1, 2])
    moved = {"theme": "taman", "time": "malam", "cols": 3, "rows": 2, "cells": {"2,1": 1, "0,1": 2, "1,0": "bangku"}}
    assert update_layout(tmp_path, moved, [1, 2])["cells"] == moved["cells"]
    again = load_layout(tmp_path, [1, 2])
    assert (again["cells"], again["time"], again["cols"]) == (moved["cells"], "malam", 3)
    assert lay["theme"] == "taman"


def test_bad_layout_from_browser_is_cleaned(tmp_path):
    load_layout(tmp_path, [1, 2])
    bad = {"theme": "luar_angkasa", "time": "x", "cols": 99, "rows": True,
           "cells": {"0,0": 1, "1,1": 1, "9,9": 2, "a,b": "kolam", "1,0": "<script>", "0,1": 77}}
    lay = update_layout(tmp_path, bad, [1, 2])
    assert (lay["theme"], lay["time"], lay["cols"], lay["rows"]) == ("taman", "auto", 2, 2)
    assert plants_in(lay) == [1, 2] and set(lay["cells"].values()) <= {1, 2, *THEMES["taman"]}
    assert update_layout(tmp_path, "rusak", [1, 2])["cells"] == lay["cells"]


def test_switching_theme_swaps_decor_for_the_new_template_but_keeps_plants(tmp_path):
    lay = load_layout(tmp_path, [1])
    lay = update_layout(tmp_path, {**lay, "cols": 3, "rows": 3, "cells": {"1,1": 1, "0,1": "bambu"}}, [1])
    lay = update_layout(tmp_path, {**lay, "theme": "jepang"}, [1])
    assert lay["cells"]["1,1"] == 1
    decor = [v for v in lay["cells"].values() if isinstance(v, str)]
    assert decor and set(decor) <= set(THEMES["jepang"])


def test_corrupt_layout_file_starts_fresh(tmp_path):
    (tmp_path / "kebun3d.json").write_text("{rusak", encoding="utf-8")
    assert plants_in(load_layout(tmp_path, [4])) == [4]


def test_new_japanese_buildings_can_be_placed(tmp_path):
    lay = load_layout(tmp_path, [])
    kinds = ["aula", "rumah", "zen", "lentera", "matsu", "bambu"]
    cells = {f"{i % 3},{i // 3}": k for i, k in enumerate(kinds)}
    lay = update_layout(tmp_path, {**lay, "theme": "jepang", "cols": 3, "rows": 2, "cells": cells}, [])
    lay = update_layout(tmp_path, {**lay, "cells": cells}, [])
    assert lay["cells"] == cells
