"""API untuk frontend React. Fungsi endpoint dipanggil langsung (tanpa server HTTP)."""
from datetime import date

import pytest
from fastapi import HTTPException

from airbloom.garden import GardenStore


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("AIRBLOOM_USER_DIR", str(tmp_path / "user"))
    monkeypatch.setenv("AIRBLOOM_LLM", "none")
    monkeypatch.setenv("AIRBLOOM_EMBED", "hash")
    monkeypatch.setenv("AIRBLOOM_MIN_SCORE", "0")
    monkeypatch.setenv("AIRBLOOM_RAG_DIR", str(tmp_path / "rag"))
    monkeypatch.setenv("AIRBLOOM_MODEL_DIR", str(tmp_path / "tidak-ada"))
    return tmp_path


@pytest.fixture
def api():
    from api import main
    return main


def test_catalog_search(api):
    assert [p["name"] for p in api.catalog(q="cabe")] == ["Cabai"]


def test_garden_lists_plants_with_status_and_entries(api, env):
    store = GardenStore(env / "user")
    gp = store.add_plant("selada", "Selada balkon", date(2026, 12, 1))
    store.add_entry(gp, "catatan", date(2026, 12, 2), "daun pertama", today=date(2026, 12, 2))
    g = api.garden()
    p = g["plants"][0]
    assert p["nickname"] == "Selada balkon" and p["status"] in ("sehat", "haus", "siap_panen", "perlu_dicek")
    assert p["entries"][0]["note"] == "daun pertama" and "menyiram" in p["watering"]["message"].lower()
    assert g["layout"]["cells"] and g["tiles"][0]["id"] == gp


def test_add_plant_and_bad_entry_date(api):
    gid = api.add_plant(api.NewPlant(plant_id="tomat", nickname="Tomat teras"))["id"]
    with pytest.raises(HTTPException) as e:
        api.save_entry(gid, "siram", date(2000, 1, 1), "", None)
    assert e.value.status_code == 400 and "sebelum" in e.value.detail


def test_photo_path_cannot_escape(api):
    with pytest.raises(HTTPException) as e:
        api.photo("..%2Fkebun.db")
    assert e.value.status_code == 404


def test_ask_without_llm_returns_guide_snippets(api):
    a = api.ask(api.Question(question="Berapa kali sehari cabai harus disiram?"))
    assert a["status"] == "fallback" and a["chunks"] and a["chunks"][0]["sources"][0]["url"].startswith("https://")


def test_ask_dose_question_is_refused(api):
    a = api.ask(api.Question(question="Berapa dosis fungisida untuk tomat?"))
    assert a["status"] == "dose" and "penyuluh" in a["text"]


def test_ask_stream_sends_ndjson_events_ending_with_done(api):
    import asyncio
    import json
    body = api.Question(question="Kalau di pot gimana?", history=[{"q": "Kapan cabai disiram?", "a": "Tiap hari."}])
    resp = api.ask_stream(body)

    async def collect():
        return [x async for x in resp.body_iterator]
    events = [json.loads(line) for line in "".join(
        x if isinstance(x, str) else x.decode() for x in asyncio.run(collect())).splitlines()]
    assert resp.media_type == "application/x-ndjson"
    assert events[-1]["type"] == "done" and events[-1]["status"] == "fallback"
    titles = [c["title"].split(" ")[0] for c in events[-1]["chunks"]]
    assert "Cabai" in titles and set(titles) <= {"Cabai", "Umum"}  # tanaman dari pertanyaan sebelumnya


def test_story_to_criteria_then_recommend(api):
    c = api.criteria(api.Story(story="kamar kos, meja dekat jendela, jarang kena matahari"))["criteria"]
    r = api.recommend(api.CriteriaIn(criteria=c))
    names = [i["name"] for i in r["items"]]
    assert "Lidah mertua" in names and "Cabai" not in names and r["items"][0]["reason"]


def test_recommend_asks_back_when_light_missing(api):
    r = api.recommend(api.CriteriaIn(criteria={"location": "pot_balkon"}))
    assert r["missing"] == ["cahaya"] and r["items"] == []


def test_diagnose_without_model_says_not_ready(api):
    gid = api.add_plant(api.NewPlant(plant_id="tomat", nickname="Tomat"))["id"]
    with pytest.raises(HTTPException) as e:
        api.run_diagnose(gid, b"bukan foto")
    assert e.value.status_code == 503 and "belum siap" in e.value.detail


def test_diagnose_unsupported_plant(api):
    gid = api.add_plant(api.NewPlant(plant_id="lidah-mertua", nickname="Lidah"))["id"]
    assert api.run_diagnose(gid, b"x")["status"] == "unsupported"


def test_local_brain_is_warmed_even_when_gemini_is_primary(api):
    class Brain:
        def __init__(self, name, warm=None):
            self.name, self.warmed = name, False
            if warm:
                self.warm = lambda: setattr(self, "warmed", True)
    gemini, ollama = Brain("gemini"), Brain("ollama", warm=True)
    api.warm_local([gemini, ollama])
    assert ollama.warmed
