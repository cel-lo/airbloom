import json
import shutil
from pathlib import Path

import pytest

from airbloom.rag.corpus import build_corpus

FIX = Path(__file__).parent / "fixtures"
ROOT = Path(__file__).parent.parent


def disease(cid, healthy):
    return {"id": cid, "plant_id": "cabai-rawit", "name": cid, "healthy": healthy, "pv_label": cid,
            "plantdoc_folder": None, "summary": f"ringkasan {cid}", "actions": ["Buang daun sakit."],
            "sources": [] if healthy else [{"title": "Sumber P", "url": "https://example.org/p"}]}


@pytest.fixture
def data_dir(tmp_path):
    shutil.copy(FIX / "plants.json", tmp_path / "plants.json")
    shutil.copytree(FIX / "guides", tmp_path / "guides")
    (tmp_path / "disease").mkdir()
    (tmp_path / "disease/classes.json").write_text(
        json.dumps([disease("cabai-rawit-sehat", True), disease("cabai-rawit-bercak", False)]), encoding="utf-8")
    return tmp_path


def test_corpus_has_guide_and_disease_chunks(data_dir):
    chunks = build_corpus(data_dir)
    assert len(chunks) == 10
    ids = [c.id for c in chunks]
    assert "guide:selada:Menyiram" in ids and "disease:cabai-rawit-bercak" in ids
    assert ids == sorted(ids)


def test_chunk_text_prefixed_with_plant_name(data_dir):
    by_id = {c.id: c for c in build_corpus(data_dir)}
    assert by_id["guide:selada:Menyiram"].text.startswith("Selada — Menyiram:")
    assert "jangan tergenang" in by_id["guide:selada:Menyiram"].text
    assert by_id["disease:cabai-rawit-bercak"].text.startswith("Cabai rawit — cabai-rawit-bercak:")
    assert "Buang daun sakit." in by_id["disease:cabai-rawit-bercak"].text
    assert by_id["guide:selada:Menyiram"].plant_id == "selada"


def test_every_chunk_has_source_except_healthy(data_dir):
    for c in build_corpus(data_dir):
        assert c.sources or c.id == "disease:cabai-rawit-sehat", c.id


def test_corpus_without_disease_classes(data_dir):
    shutil.rmtree(data_dir / "disease")
    assert len(build_corpus(data_dir)) == 8


def test_real_corpus_builds():
    chunks = build_corpus(ROOT / "data")
    assert 220 <= len(chunks) <= 260  # 31 panduan (4-7 bagian), dasar berkebun, dan kelas penyakit
    assert len({c.id for c in chunks}) == len(chunks)


def test_general_guide_chunks_belong_to_no_plant(data_dir):
    (data_dir / "umum.md").write_text("# Dasar\n\n## Mulsa\nMulsa menahan lembap.\n"
                                      "Sumber: [Panduan](https://example.org/m)\n", encoding="utf-8")
    c = next(c for c in build_corpus(data_dir) if c.id == "guide:umum:Mulsa")
    assert c.plant_id is None and c.title == "Umum — Mulsa" and c.sources[0].url == "https://example.org/m"
