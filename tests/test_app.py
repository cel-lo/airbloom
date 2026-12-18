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


@pytest.fixture
def tanya_env(tmp_path, monkeypatch):
    """Tanpa otak dan tanpa unduhan model: embedder kantong-kata, ambang 0."""
    monkeypatch.setenv("AIRBLOOM_LLM", "none")
    monkeypatch.setenv("AIRBLOOM_EMBED", "hash")
    monkeypatch.setenv("AIRBLOOM_MIN_SCORE", "0")
    monkeypatch.setenv("AIRBLOOM_RAG_DIR", str(tmp_path / "rag"))


def ask(question):
    at = run("pages/4_Tanya_Master.py")
    at.chat_input[0].set_value(question).run()
    assert not at.exception, at.exception
    return at


def test_tanya_without_llm_shows_snippets(tanya_env):
    body = texts(ask("Berapa kali sehari cabai harus disiram?"))
    assert "Asisten sedang tidak tersedia" in body
    assert "Cabai —" in body and "Sumber:" in body and "https://" in body
    assert "bisa keliru" in body


def test_tanya_dose_question_template(tanya_env):
    body = texts(ask("Berapa dosis fungisida untuk tomat?"))
    assert "label produk" in body and "penyuluh" in body


def test_tanya_lists_garden_plants_and_general(tanya_env, user_dir):
    GardenStore(user_dir).add_plant("tomat", "Tomat teras", date(2026, 12, 1))
    at = run("pages/4_Tanya_Master.py")
    assert list(at.selectbox[0].options) == ["Pertanyaan umum", "Tomat teras"]


def test_tanya_general_question_without_plant_searches_all_guides(tanya_env):
    body = texts(ask("Bagaimana cara merawat kucing yang sakit?"))
    assert "pilih tanaman" not in body
    assert "Asisten sedang tidak tersedia" in body or "belum punya sumber" in body


def test_tanya_bad_min_score_does_not_crash(tanya_env, monkeypatch):
    monkeypatch.delenv("AIRBLOOM_MIN_SCORE")
    monkeypatch.setenv("AIRBLOOM_MIN_SCORE", "bukan angka")  # nilai rusak tidak boleh membuat halaman crash
    body = texts(ask("Berapa kali sehari cabai harus disiram?"))
    assert "Cabai —" in body or "belum punya sumber" in body


@pytest.fixture
def saran_env(monkeypatch):
    """Tanpa otak: cerita dibaca dengan kata kunci, alasan dari templat."""
    monkeypatch.setenv("AIRBLOOM_LLM", "none")


def saran(story=None, **fields):
    at = run("pages/0_Saran_Tanaman.py")
    if story:
        at.text_area(key="cerita").input(story)
        at.button(key="isi").click().run()
    for name, value in fields.items():
        at.selectbox(key=f"f_{name}").set_value(value)
    at.button(key="cari_tanaman").click().run()
    assert not at.exception, at.exception
    return at


def test_saran_from_story_shows_plants(saran_env):
    at = saran("kamar kos, meja dekat jendela, jarang kena matahari")
    names = [s.value for s in at.subheader]
    assert "Lidah mertua" in names and "Cabai" not in names
    assert "cocok untuk dalam ruangan dekat jendela" in texts(at)


def test_saran_asks_back_when_light_unknown(saran_env):
    at = saran("ada balkon, pengen nanam sayur")
    assert at.selectbox(key="f_location").value == "pot_balkon"
    assert "cahaya" in " ".join(w.value for w in at.warning).lower()
    assert not at.subheader


def test_saran_shows_limiting_when_empty(saran_env):
    at = saran(location="dalam_ruang", light="tinggi", goal="pangan")
    assert not at.subheader
    assert "Yang membatasi" in texts(at) and "tujuan" in texts(at)


def test_saran_add_to_kebunku(saran_env, user_dir):
    at = saran(location="dalam_ruang", light="rendah")
    at.button(key="add-lidah-mertua").click().run()
    assert not at.exception, at.exception
    assert [gp.plant_id for gp in GardenStore(user_dir).list_plants()] == ["lidah-mertua"]


def test_home_links_saran():
    at = run("Home.py")
    assert "Saran_Tanaman" in [link.proto.page for link in at.get("page_link")]


def test_saran_optional_fields_default_to_any(saran_env):
    at = run("pages/0_Saran_Tanaman.py")
    for name in ("time", "goal", "hot", "quick_harvest"):
        assert at.selectbox(key=f"f_{name}").index == 0, name  # "Tidak masalah", bukan "Pilih dulu"
    assert at.selectbox(key="f_light").index is None


def test_saran_results_cleared_when_form_changes(saran_env):
    at = saran(location="dalam_ruang", light="rendah")
    assert at.subheader
    at.selectbox(key="f_location").set_value("pekarangan").run()
    assert not at.subheader


def test_saran_accepts_quick_harvest_false(saran_env):
    at = run("pages/0_Saran_Tanaman.py")
    at.session_state["f_quick_harvest"] = False  # otak kadang mengisi false
    at.run()
    assert not at.exception, at.exception


def test_kebunku_switches_plant_with_selectbox(user_dir):
    store = GardenStore(user_dir)
    store.add_plant("selada", "Selada balkon", date(2026, 12, 1))
    store.add_plant("selada", "Selada teras", date(2026, 12, 5))
    at = run("pages/2_Kebunku.py")
    assert at.subheader[0].value == "Selada balkon"
    at.selectbox(key="pilih").select_index(1).run()
    assert not at.exception, at.exception
    assert at.subheader[0].value == "Selada teras"
