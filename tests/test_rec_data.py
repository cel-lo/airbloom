import json
from collections import Counter
from pathlib import Path

from airbloom.catalog import Catalog
from airbloom.kb import LIGHTS, LOCATIONS

ROOT = Path(__file__).parent.parent
ALLOWED = {"location": set(LOCATIONS), "light": set(LIGHTS), "time": {"sedikit", "sedang", "banyak"},
           "goal": {"pangan", "hias", "keduanya"}, "hot": {True, False}, "quick_harvest": {True, False}}


def load():
    lines = (ROOT / "data/rec/descriptions.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_descriptions_valid():
    rows = load()
    ids = {p.id for p in Catalog.load(ROOT / "data").plants}
    assert len(rows) == 30 and len({r["id"] for r in rows}) == 30
    for r in rows:
        assert r["text"].strip()
        assert set(r["expected"]) == set(ALLOWED), r["id"]
        for field, value in r["expected"].items():
            assert value is None or value in ALLOWED[field], (r["id"], field, value)
        assert all(pid in ids and grade in (1, 2) for pid, grade in r.get("relevant", {}).items()), r["id"]
    ask_back = [r for r in rows if r["expected"]["location"] is None or r["expected"]["light"] is None]
    assert len(ask_back) >= 5
    assert all(not r.get("relevant") for r in ask_back)
    rankable = [r for r in rows if r not in ask_back and r.get("relevant")]
    assert len(rankable) >= 24
    places = Counter(r["expected"]["location"] for r in rows)
    assert all(places[loc] >= 3 for loc in LOCATIONS)
    assert sum(r["expected"]["goal"] == "hias" for r in rows) >= 5
