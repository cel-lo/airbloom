import json
import shutil
from pathlib import Path

import pytest

from airbloom.catalog import Catalog, check_data

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def data_dir(tmp_path):
    shutil.copy(FIX / "plants.json", tmp_path / "plants.json")
    shutil.copytree(FIX / "guides", tmp_path / "guides")
    return tmp_path


def test_load_sorts_by_local_name(data_dir):
    cat = Catalog.load(data_dir)
    assert [p.local_name for p in cat.plants] == ["Cabai rawit", "Selada"]


def test_get_returns_none_for_unknown(data_dir):
    assert Catalog.load(data_dir).get("tidak-ada") is None


def test_search_matches_alias_case_insensitive(data_dir):
    assert [p.id for p in Catalog.load(data_dir).search("CABE")] == ["cabai-rawit"]


def test_search_matches_scientific_name(data_dir):
    assert [p.id for p in Catalog.load(data_dir).search("lactuca")] == ["selada"]


def test_search_combines_filters(data_dir):
    cat = Catalog.load(data_dir)
    assert [p.id for p in cat.search(location="pot_balkon", light="sedang")] == ["selada"]
    assert cat.search(group="sayur_buah", location="pot_balkon", light="sedang") == []


def test_guide_parses_sections_and_sources(data_dir):
    guide = Catalog.load(data_dir).guide("selada")
    assert [s.title for s in guide.sections] == ["Menanam", "Menyiram", "Memupuk", "Masalah umum"]
    assert all(s.sources for s in guide.sections)
    assert guide.sections[1].sources[1].url == "https://example.org/b"
    assert "Sumber:" not in guide.sections[0].text


def test_check_data_clean_fixture(data_dir):
    assert check_data(data_dir) == []


def test_check_data_reports_missing_guide(data_dir):
    (data_dir / "guides" / "selada.md").unlink()
    problems = check_data(data_dir)
    assert len(problems) == 1 and "selada" in problems[0]


def test_check_data_reports_section_without_source(data_dir):
    path = data_dir / "guides" / "selada.md"
    path.write_text(path.read_text(encoding="utf-8").replace(
        "Sumber: [Contoh B](https://example.org/b)\n", "", 1), encoding="utf-8")
    problems = check_data(data_dir)
    assert any("Masalah umum" in p for p in problems)


def test_check_data_reports_missing_required_section(data_dir):
    path = data_dir / "guides" / "selada.md"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("## Memupuk", "## Lainnya"), encoding="utf-8")
    assert any("Memupuk" in p for p in check_data(data_dir))


def test_check_data_reports_duplicate_id(data_dir):
    plants = json.loads((data_dir / "plants.json").read_text(encoding="utf-8"))
    plants.append(plants[0])
    (data_dir / "plants.json").write_text(json.dumps(plants), encoding="utf-8")
    assert any("ganda" in p for p in check_data(data_dir))


def test_check_data_reports_invalid_plant(data_dir):
    plants = json.loads((data_dir / "plants.json").read_text(encoding="utf-8"))
    plants[0]["difficulty"] = 7
    (data_dir / "plants.json").write_text(json.dumps(plants), encoding="utf-8")
    assert any("kesulitan" in p for p in check_data(data_dir))


@pytest.mark.parametrize("field,value", [("group", ["x"]), ("locations", [{}]), ("lights", [["a"]]),
                                         ("id", ["a"]), ("heat_tolerance", {"a": 1})])
def test_check_data_reports_wrong_types_without_crashing(data_dir, field, value):
    plants = json.loads((data_dir / "plants.json").read_text(encoding="utf-8"))
    plants[0][field] = value
    (data_dir / "plants.json").write_text(json.dumps(plants), encoding="utf-8")
    assert check_data(data_dir)


def test_check_data_reports_non_utf8_guide(data_dir):
    (data_dir / "guides" / "selada.md").write_bytes("## Menanam\nkopi \xe9".encode("latin-1"))
    assert any("selada" in p for p in check_data(data_dir))


def test_real_data_is_clean():
    assert check_data(Path(__file__).resolve().parents[1] / "data") == []


def test_real_catalog_is_complete_and_clean():
    root = Path(__file__).resolve().parents[1] / "data"
    cat = Catalog.load(root)
    assert 25 <= len(cat.plants) <= 35
    assert check_data(root) == []
    by_group = {g: [p for p in cat.plants if p.group == g] for g in ("sayur_daun", "sayur_buah", "herba", "hias")}
    assert all(len(v) >= 5 for v in by_group.values()), {g: len(v) for g, v in by_group.items()}
