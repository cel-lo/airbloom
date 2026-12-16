import copy

import pytest

from airbloom.kb import parse_plant, validate_plant


def valid_raw():
    return copy.deepcopy({
        "id": "cabai-rawit",
        "local_name": "Cabai rawit",
        "scientific_name": "Capsicum frutescens",
        "aliases": ["cabe rawit"],
        "group": "sayur_buah",
        "locations": ["pot_balkon", "pekarangan"],
        "lights": ["tinggi"],
        "water_interval_days": 2,
        "difficulty": 2,
        "days_to_harvest": 90,
        "mature_size_cm": 100,
        "heat_tolerance": "high",
        "season_notes": {"hujan": "Jaga drainase pot.", "kemarau": "Siram pagi dan sore."},
        "common_problems": ["kutu daun"],
        "supported_by_disease_model": False,
        "sources": [{"title": "Panduan budidaya cabai", "url": "https://example.org/cabai"}],
    })


def test_valid_plant_has_no_errors():
    assert validate_plant(valid_raw()) == []


def test_missing_sources_is_error():
    raw = valid_raw()
    raw["sources"] = []
    errors = validate_plant(raw)
    assert any("sumber" in e for e in errors)


def test_unknown_group_location_light_rejected():
    raw = valid_raw()
    raw["group"] = "pohon"
    raw["locations"] = ["atap"]
    raw["lights"] = ["redup"]
    assert len(validate_plant(raw)) == 3


def test_difficulty_out_of_range():
    raw = valid_raw()
    raw["difficulty"] = 4
    assert validate_plant(raw)


def test_id_must_be_slug():
    raw = valid_raw()
    raw["id"] = "Cabai Rawit"
    assert validate_plant(raw)


def test_heat_tolerance_accepts_unknown():
    raw = valid_raw()
    raw["heat_tolerance"] = "unknown"
    assert validate_plant(raw) == []


def test_season_notes_keys():
    raw = valid_raw()
    raw["season_notes"] = {"semi": "x"}
    assert validate_plant(raw)


def test_parse_plant_raises_with_all_messages():
    raw = valid_raw()
    raw["difficulty"] = 9
    raw["sources"] = []
    with pytest.raises(ValueError) as exc:
        parse_plant(raw)
    msg = str(exc.value)
    assert "sumber" in msg and "kesulitan" in msg


def test_parse_plant_returns_typed_plant():
    plant = parse_plant(valid_raw())
    assert plant.id == "cabai-rawit"
    assert plant.locations == ("pot_balkon", "pekarangan")
    assert plant.sources[0].url == "https://example.org/cabai"


def test_difficulty_accepts_null_when_unknown():
    raw = valid_raw()
    raw["difficulty"] = None
    assert validate_plant(raw) == []
    assert parse_plant(raw).difficulty is None
