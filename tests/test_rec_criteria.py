from airbloom.rag.llm import LLMUnavailable
from airbloom.rec.criteria import (Criteria, extract_criteria, keyword_criteria, missing_required,
                                   validate_criteria)


class Brain:
    def __init__(self, name, reply=None, error=False):
        self.name, self.reply, self.error = name, reply, error

    def generate(self, system, prompt):
        if self.error:
            raise LLMUnavailable("mati")
        return self.reply


def test_validate_keeps_valid_and_nulls_invalid():
    c, invalid = validate_criteria({"location": "balkon", "light": "tinggi", "hot": "ya", "time": None})
    assert c == Criteria(light="tinggi")
    assert invalid == ("location", "hot")


def test_missing_required():
    assert missing_required(Criteria(light="tinggi")) == ["location"]
    assert missing_required(Criteria(location="pekarangan", light="sedang")) == []


def test_keywords_balcony_hot_busy():
    c = keyword_criteria("kos, balkon panas siang, sering pergi")
    assert (c.location, c.light, c.time, c.hot) == ("pot_balkon", "tinggi", "sedikit", True)


def test_keywords_shade_indoor():
    c = keyword_criteria("meja kantor, jarang kena matahari")
    assert (c.location, c.light) == ("dalam_ruang", "rendah")


def test_keywords_leave_unsaid_null():
    c = keyword_criteria("pengen nanam sayur")
    assert c.goal == "pangan" and c.location is None and c.light is None and c.hot is None


def test_llm_extraction_used():
    reply = 'Berikut hasilnya:\n{"location": "pekarangan", "light": "tinggi", "goal": "pangan", "quick_harvest": true}'
    ex = extract_criteria("halaman terik, mau sayur cepat panen", [Brain("otak-a", reply)])
    assert ex.criteria == Criteria(location="pekarangan", light="tinggi", goal="pangan", quick_harvest=True)
    assert ex.brain == "otak-a" and ex.invalid == () and ex.seconds >= 0


def test_llm_invalid_values_become_null():
    ex = extract_criteria("x", [Brain("otak-a", '{"location": "balkon", "light": "sedang", "time": 3}')])
    assert ex.criteria == Criteria(light="sedang")
    assert ex.invalid == ("location", "time")


def test_broken_json_falls_back_to_keywords():
    brains = [Brain("otak-a", "maaf saya tidak paham"), Brain("otak-b", error=True)]
    ex = extract_criteria("balkon kena matahari langsung", brains)
    assert ex.brain == "kata-kunci"
    assert (ex.criteria.location, ex.criteria.light) == ("pot_balkon", "tinggi")


def test_no_llms_uses_keywords():
    assert extract_criteria("halaman teduh", []).brain == "kata-kunci"


def test_single_item_list_unwrapped():
    c, invalid = validate_criteria({"location": ["pot_balkon"], "light": ["tinggi", "sedang"], "hot": [True]})
    assert c == Criteria(location="pot_balkon", hot=True)
    assert invalid == ("light",)


def test_prompt_shows_choices_as_text_not_lists():
    from airbloom.rec.criteria import SYSTEM_PROMPT
    assert "[" not in SYSTEM_PROMPT and "pot_balkon / pekarangan / dalam_ruang" in SYSTEM_PROMPT


def test_true_false_strings_accepted():
    c, invalid = validate_criteria({"hot": "true", "quick_harvest": "False", "location": "ya"})
    assert (c.hot, c.quick_harvest) == (True, False) and invalid == ("location",)


def test_keywords_do_not_read_negation_inside_words():
    assert keyword_criteria("Mau tanam bunga matahari di halaman yang terik").light == "tinggi"
    assert keyword_criteria("Halaman rumah juga kena matahari langsung, mau sayur").light == "tinggi"
    assert keyword_criteria("Balkon kosku juga panas siang").hot is True
    assert keyword_criteria("ada lahan kosong di samping rumah").location == "pekarangan"


def test_unreadable_reply_does_not_try_next_brain():
    second = Brain("otak-b", '{"location": "pekarangan", "light": "tinggi"}')
    ex = extract_criteria("balkon kena matahari langsung", [Brain("otak-a", "Maaf, saya tidak bisa."), second])
    assert ex.brain == "kata-kunci" and ex.criteria.location == "pot_balkon"
