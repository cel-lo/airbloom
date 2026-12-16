import json
from pathlib import Path

import pytest

from airbloom.catalog import check_data
from airbloom.disease_classes import load_classes, validate_classes

ROOT = Path(__file__).parent.parent
PLANTS = {
    "cabai": {"id": "cabai", "supported_by_disease_model": True},
    "selada": {"id": "selada", "supported_by_disease_model": False},
}


def cls(**over):
    base = {"id": "cabai-sehat", "plant_id": "cabai", "name": "Sehat", "healthy": True,
            "pv_label": "Pepper,_bell___healthy", "plantdoc_folder": "Bell_pepper leaf",
            "summary": "Daun hijau merata.", "actions": [], "sources": []}
    return base | over


SICK = cls(id="cabai-bercak", name="Bercak bakteri", healthy=False, pv_label="Pepper,_bell___Bacterial_spot",
           plantdoc_folder=None, actions=["Buang daun sakit."],
           sources=[{"title": "Contoh", "url": "https://example.org/x"}])


def test_real_classes_valid():
    raw_plants = json.loads((ROOT / "data/plants.json").read_text(encoding="utf-8"))
    plants = {p["id"]: p for p in raw_plants}
    raw = json.loads((ROOT / "data/disease/classes.json").read_text(encoding="utf-8"))
    assert validate_classes(raw, plants) == []
    classes = load_classes(ROOT / "data")
    assert len(classes) == 21
    assert all(plants[c.plant_id]["supported_by_disease_model"] for c in classes)


def test_valid_minimal_set():
    assert validate_classes([cls(), SICK], PLANTS) == []


@pytest.mark.parametrize("plant_id", ["selada", "anggrek"])
def test_unknown_or_unsupported_plant_rejected(plant_id):
    problems = validate_classes([cls(plant_id=plant_id)], PLANTS)
    assert any(plant_id in p for p in problems)


def test_duplicate_ids_and_pv_labels_rejected():
    problems = validate_classes([cls(), cls(), SICK | {"pv_label": cls()["pv_label"]}], PLANTS)
    assert any("id ganda" in p for p in problems)
    assert any("pv_label ganda" in p for p in problems)


def test_each_supported_plant_has_healthy_class():
    problems = validate_classes([SICK], PLANTS)
    assert any("cabai" in p and "sehat" in p for p in problems)


def test_sick_class_needs_source_and_wrong_types_do_not_crash():
    assert any("Sumber" in p for p in validate_classes([cls(), SICK | {"sources": []}], PLANTS))
    assert validate_classes([cls(), {"id": 5, "actions": "x"}], PLANTS)
    assert validate_classes("bukan daftar", PLANTS)


def test_load_classes_sorted_by_id(tmp_path):
    (tmp_path / "disease").mkdir()
    (tmp_path / "disease/classes.json").write_text(json.dumps([SICK, cls()]), encoding="utf-8")
    assert [c.id for c in load_classes(tmp_path)] == ["cabai-bercak", "cabai-sehat"]
    assert load_classes(tmp_path)[0].sources[0].url == "https://example.org/x"


def test_check_data_reports_bad_classes(tmp_path):
    (tmp_path / "guides").mkdir()
    (tmp_path / "plants.json").write_text("[]", encoding="utf-8")
    (tmp_path / "disease").mkdir()
    (tmp_path / "disease/classes.json").write_text(json.dumps([cls()]), encoding="utf-8")
    assert any("cabai" in p for p in check_data(tmp_path))
