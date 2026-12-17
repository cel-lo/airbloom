from pathlib import Path

from airbloom.catalog import Catalog
from airbloom.kb import parse_plant
from airbloom.rec.criteria import Criteria
from airbloom.rec.rank import baseline, feasible, recommend

ROOT = Path(__file__).parent.parent


def plant(pid, group="sayur_daun", locations=("pot_balkon",), lights=("tinggi",), difficulty=None,
          heat="unknown", harvest=None):
    return parse_plant({
        "id": pid, "local_name": pid.replace("-", " ").capitalize(), "scientific_name": "X y", "group": group,
        "locations": list(locations), "lights": list(lights), "water_interval_days": None,
        "difficulty": difficulty, "days_to_harvest": harvest, "mature_size_cm": None, "heat_tolerance": heat,
        "supported_by_disease_model": False, "sources": [{"title": "S", "url": "https://x.org"}]})


SUN = Criteria(location="pot_balkon", light="tinggi")


def ids(rec):
    return [s.plant.id for s in rec.items]


def test_filter_location_light_goal():
    a = plant("a")
    yard = plant("yard", locations=("pekarangan",))
    shade = plant("shade", lights=("rendah",))
    flower = plant("flower", group="hias")
    assert feasible(a, SUN) and not feasible(yard, SUN) and not feasible(shade, SUN)
    assert feasible(flower, SUN) and not feasible(flower, Criteria("pot_balkon", "tinggi", goal="pangan"))
    assert not feasible(a, Criteria("pot_balkon", "tinggi", goal="hias"))
    assert feasible(a, Criteria("pot_balkon", "tinggi", goal="keduanya"))


def test_easy_beats_hard_when_busy():
    plants = [plant("hard", difficulty=3), plant("easy", difficulty=1), plant("mid", difficulty=2)]
    rec = recommend(plants, Criteria("pot_balkon", "tinggi", time="sedikit"))
    assert ids(rec) == ["easy", "mid", "hard"]
    assert [s.score for s in rec.items] == [0.5, 0.25, 0.0]
    assert "mudah dirawat" in rec.items[0].reasons


def test_heat_only_counts_when_hot():
    plants = [plant("b-cool", heat="low"), plant("a-hot", heat="high")]
    assert ids(recommend(plants, Criteria("pot_balkon", "tinggi", hot=True)))[0] == "a-hot"
    calm = recommend(plants, SUN)
    assert calm.items[0].score == calm.items[1].score
    assert all("tahan panas" not in s.reasons for s in calm.items)


def test_quick_harvest_prefers_short_days():
    plants = [plant("slow", harvest=120), plant("mid", harvest=60), plant("fast", harvest=20)]
    rec = recommend(plants, Criteria("pot_balkon", "tinggi", quick_harvest=True))
    assert ids(rec) == ["fast", "mid", "slow"]
    assert "bisa dipanen sekitar 20 hari" in rec.items[0].reasons


def test_unknown_attribute_earns_nothing():
    rec = recommend([plant("x", heat="unknown")], Criteria("pot_balkon", "tinggi", hot=True))
    s = rec.items[0]
    assert s.score == 0.0
    assert "tahan panas" not in s.reasons and "mudah dirawat" not in s.reasons


def test_ties_sorted_by_name():
    assert ids(recommend([plant("zeta"), plant("alfa")], SUN)) == ["alfa", "zeta"]


def test_limiting_names_binding_filter():
    plants = [plant("p", locations=("dalam_ruang",), lights=("rendah",))]
    rec = recommend(plants, Criteria("dalam_ruang", "tinggi"))
    assert rec.items == ()
    assert len(rec.limiting) == 1 and rec.limiting[0].startswith("cahaya")
    full = recommend([plant(str(i) + "x") for i in range(6)], SUN)
    assert len(full.items) == 5 and full.limiting == ()


def test_baseline_is_filtered_alphabetical():
    plants = [plant("zeta", difficulty=1), plant("alfa", difficulty=3), plant("out", lights=("rendah",))]
    assert [p.id for p in baseline(plants, Criteria("pot_balkon", "tinggi", time="sedikit"))] == ["alfa", "zeta"]


def test_real_catalog_indoor_shade():
    plants = Catalog.load(ROOT / "data").plants
    rec = recommend(plants, Criteria("dalam_ruang", "rendah"))
    assert set(ids(rec)) == {"lidah-mertua", "sirih-gading", "lili-paris", "zamioculcas", "keladi"}
    sunny = recommend(plants, Criteria("dalam_ruang", "tinggi"))
    assert ids(sunny) == ["puring"] and sunny.limiting  # kurang dari 5, jadi syarat pembatas disebut
