from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from airbloom.garden import GardenStore

APP = Path(__file__).resolve().parents[1] / "app"


@pytest.fixture(autouse=True)
def user_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AIRBLOOM_USER_DIR", str(tmp_path))
    return tmp_path


def run(page):
    at = AppTest.from_file(str(APP / page), default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    return at


def texts(at):
    return " ".join(m.value for m in [*at.markdown, *at.caption, *at.info, *at.subheader, *at.warning, *at.error])


def test_home_runs_without_exception():
    run("Home.py")


def test_catalog_search_filters_results():
    at = run("pages/1_Katalog.py")
    at.text_input(key="cari").input("cabe").run()
    names = [s.value for s in at.subheader]
    assert names == ["Cabai"]


def test_kebunku_empty_state():
    at = run("pages/2_Kebunku.py")
    assert "Kebunku masih kosong. Tambahkan tanaman dari Katalog." in texts(at)


def test_kebunku_shows_entry_after_add(user_dir):
    store = GardenStore(user_dir)
    gp = store.add_plant("selada", "Selada balkon", date(2026, 12, 1))
    store.add_entry(gp, "catatan", date(2026, 12, 2), "daun pertama muncul", today=date(2026, 12, 2))
    at = run("pages/2_Kebunku.py")
    body = texts(at)
    assert "daun pertama muncul" in body
    assert "menyiram" in body.lower()


def test_broken_data_shows_message_instead_of_crash(tmp_path, monkeypatch):
    import shutil
    data = tmp_path / "data"
    shutil.copytree(Path(__file__).parent / "fixtures", data)
    (data / "guides" / "selada.md").unlink()
    monkeypatch.setenv("AIRBLOOM_DATA_DIR", str(data))
    at = run("pages/1_Katalog.py")
    assert any("selada" in e.value for e in at.error)


def test_garden_accepts_cek_foto_kind(user_dir):
    store = GardenStore(user_dir)
    gp = store.add_plant("tomat", "Tomat", date(2026, 12, 1))
    store.add_entry(gp, "cek_foto", date(2026, 12, 2), "Cek foto: belum yakin", today=date(2026, 12, 2))
    assert store.entries(gp)[0].kind == "cek_foto"


def test_cek_foto_empty_garden_message():
    at = run("pages/3_Cek_Foto.py")
    assert "Tambahkan tanaman ke Kebunku dulu." in texts(at)


def test_cek_foto_unsupported_plant_message(user_dir):
    GardenStore(user_dir).add_plant("selada", "Selada", date(2026, 12, 1))
    at = run("pages/3_Cek_Foto.py")
    assert "belum bisa dicek otomatis" in texts(at)


def test_cek_foto_without_model_shows_message(user_dir, tmp_path, monkeypatch):
    monkeypatch.setenv("AIRBLOOM_MODEL_DIR", str(tmp_path / "tidak-ada"))
    GardenStore(user_dir).add_plant("tomat", "Tomat", date(2026, 12, 1))
    at = run("pages/3_Cek_Foto.py")
    assert "Fitur cek foto belum siap di komputer ini." in texts(at)


def test_cek_foto_corrupt_model_shows_message(user_dir, tmp_path, monkeypatch):
    import json
    model_dir = tmp_path / "rusak"
    model_dir.mkdir()
    (model_dir / "model.pt").write_bytes(b"setengah tertulis")
    ids = [c["id"] for c in json.loads((APP.parent / "data/disease/classes.json").read_text(encoding="utf-8"))]
    (model_dir / "meta.json").write_text(json.dumps({"classes": sorted(ids), "threshold": 0.5}), encoding="utf-8")
    monkeypatch.setenv("AIRBLOOM_MODEL_DIR", str(model_dir))
    GardenStore(user_dir).add_plant("tomat", "Tomat", date(2026, 12, 1))
    at = run("pages/3_Cek_Foto.py")
    assert "belum siap" in texts(at)
