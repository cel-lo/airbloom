import json

from airbloom.kb import parse_plant
from airbloom.rag.llm import LLMUnavailable
from airbloom.rec.explain import explain, template_reason
from airbloom.rec.rank import Scored


def scored(pid, reasons):
    p = parse_plant({"id": pid, "local_name": pid.capitalize(), "scientific_name": "X y", "group": "sayur_daun",
                     "locations": ["pot_balkon"], "lights": ["tinggi"], "water_interval_days": None,
                     "difficulty": None, "days_to_harvest": None, "mature_size_cm": None,
                     "heat_tolerance": "unknown", "supported_by_disease_model": False,
                     "sources": [{"title": "S", "url": "https://x.org"}]})
    return Scored(p, 0.5, tuple(reasons))


BAYAM = scored("bayam", ["cocok untuk pot di balkon/teras", "mudah dirawat", "bisa dipanen sekitar 20 hari"])
TOMAT = scored("tomat", ["cocok untuk pot di balkon/teras", "cocok dengan cahaya matahari langsung"])


class Brain:
    name = "otak-a"

    def __init__(self, reply=None, error=False):
        self.reply, self.error, self.prompts = reply, error, []

    def generate(self, system, prompt):
        self.prompts.append(prompt)
        if self.error:
            raise LLMUnavailable("mati")
        return self.reply


def test_template_uses_only_reasons():
    assert template_reason(BAYAM) == ("Bayam cocok untuk pot di balkon/teras, mudah dirawat, "
                                      "dan bisa dipanen sekitar 20 hari.")
    assert template_reason(scored("x", ["mudah dirawat"])) == "X mudah dirawat."


def test_template_never_mentions_unknown():
    text = template_reason(TOMAT)  # tomat: panas unknown, panen null → tidak boleh disebut
    assert "panas" not in text and "panen" not in text


def test_llm_reasons_used_when_clean():
    brain = Brain(json.dumps({"bayam": "Bayam pas buat balkonmu: gampang dirawat dan panen sekitar 20 hari.",
                              "tomat": "Tomat suka balkon yang kena matahari langsung."}))
    reasons, used = explain((BAYAM, TOMAT), [brain])
    assert used == "otak-a"
    assert reasons["bayam"].startswith("Bayam pas") and reasons["tomat"].startswith("Tomat suka")
    assert "mudah dirawat" in brain.prompts[0]


def test_invented_number_replaced_by_template():
    reasons, used = explain((BAYAM,), [Brain(json.dumps({"bayam": "Bayam bisa panen dalam 10 hari saja."}))])
    assert reasons["bayam"] == template_reason(BAYAM) and used is None


def test_pollution_claim_replaced():
    brain = Brain(json.dumps({"bayam": "Bayam mudah dirawat.", "tomat": "Tomat juga membersihkan udara kamarmu."}))
    reasons, used = explain((BAYAM, TOMAT), [brain])
    assert reasons["tomat"] == template_reason(TOMAT)
    assert reasons["bayam"] == "Bayam mudah dirawat." and used == "otak-a"


def test_missing_id_and_bad_json_use_template():
    reasons, _ = explain((BAYAM, TOMAT), [Brain(json.dumps({"bayam": "Bayam mudah dirawat."}))])
    assert reasons["tomat"] == template_reason(TOMAT)
    reasons, used = explain((BAYAM,), [Brain("bukan json"), Brain(error=True)])
    assert reasons == {"bayam": template_reason(BAYAM)} and used is None


def test_no_llm_all_template():
    reasons, used = explain((BAYAM, TOMAT), [])
    assert reasons == {"bayam": template_reason(BAYAM), "tomat": template_reason(TOMAT)} and used is None
    assert explain((), [Brain(error=True)]) == ({}, None)


def test_numbered_keys_mapped_in_order():
    brain = Brain(json.dumps({"1": "Bayam gampang dirawat di balkon.", "2": "Tomat suka matahari langsung."}))
    reasons, used = explain((BAYAM, TOMAT), [brain])
    assert reasons == {"bayam": "Bayam gampang dirawat di balkon.", "tomat": "Tomat suka matahari langsung."}
    assert used == "otak-a"


def test_copied_fact_list_replaced():
    copied = "Bayam — cocok untuk pot di balkon/teras; mudah dirawat; bisa dipanen sekitar 20 hari"
    reasons, used = explain((BAYAM,), [Brain(json.dumps({"bayam": copied}))])
    assert reasons["bayam"] == template_reason(BAYAM) and used is None


def test_prompt_names_ids():
    brain = Brain("{}")
    explain((BAYAM, TOMAT), [brain])
    assert '"bayam"' in brain.prompts[0]


def test_care_advice_and_word_numbers_replaced():
    for item, bad in ((TOMAT, "Tomat tahan panas dan cukup disiram seminggu sekali."),
                      (BAYAM, "Bayam panen dalam dua minggu."),
                      (BAYAM, "Bayam kaya zat besi, bagus buat kesehatan keluarga.")):
        reasons, used = explain((item,), [Brain(json.dumps({item.plant.id: bad}))])
        assert reasons[item.plant.id] == template_reason(item) and used is None, bad
    ok = "Bayam gampang dirawat dan bisa dipanen sekitar 20 hari."
    assert explain((BAYAM,), [Brain(json.dumps({"bayam": ok}))])[0]["bayam"] == ok


def test_unreadable_reasons_do_not_try_next_brain():
    good = Brain(json.dumps({"bayam": "Bayam mudah dirawat."}))
    reasons, used = explain((BAYAM,), [Brain("maaf"), good])
    assert used is None and good.prompts == []


def test_light_and_care_claims_must_match_facts():
    sun = scored("serai", ["cocok untuk pot di balkon/teras", "cocok dengan cahaya matahari langsung", "perawatannya sedang"])
    for bad in ("Serai suka cahaya terang di balkon.", "Serai cocok di teras yang teduh.",
                "Serai cocok di balkon dan membutuhkan perawatan sedikit."):
        assert explain((sun,), [Brain(json.dumps({"serai": bad}))])[0]["serai"] == template_reason(sun), bad
    ok = "Serai suka matahari langsung di balkon, perawatannya sedang."
    assert explain((sun,), [Brain(json.dumps({"serai": ok}))])[0]["serai"] == ok
