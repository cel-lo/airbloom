from datetime import date

import pytest

from airbloom.garden import Entry
from airbloom.kb import Source
from airbloom.rag.assistant import Assistant, build_prompt, is_dose_question
from airbloom.rag.corpus import Chunk
from airbloom.rag.llm import LLMUnavailable
from test_kb import valid_raw

S1, S2 = Source("Panduan A", "https://example.org/a"), Source("Panduan B", "https://example.org/b")
C1 = Chunk("guide:tomat:Menyiram", "tomat", "Tomat — Menyiram", "Tomat — Menyiram: siram pagi.", (S1,))
C2 = Chunk("guide:tomat:Memupuk", "tomat", "Tomat — Memupuk", "Tomat — Memupuk: pupuk kompos.", (S1, S2))
C3 = Chunk("disease:tomat-busuk-daun", "tomat", "Tomat — Busuk daun", "Tomat — Busuk daun: cabut.", (S2,))


class FakeRetriever:
    def __init__(self, score=0.9):
        self.score, self.calls = score, []

    def search(self, query, k=5, plant_id=None):
        self.calls.append(plant_id)
        return [(c, self.score) for c in (C1, C2, C3)][:k]


class FakeLLM:
    def __init__(self, name="palsu", reply="Siram pagi [1].", fail=False):
        self.name, self.reply, self.fail, self.prompts = name, reply, fail, []

    def generate(self, system, prompt):
        self.prompts.append((system, prompt))
        if self.fail:
            raise LLMUnavailable("mati")
        return self.reply


def plant():
    from airbloom.kb import parse_plant
    return parse_plant(valid_raw() | {"id": "tomat", "local_name": "Tomat", "water_interval_days": 1})


ENTRIES = [Entry(1, 1, "cek_foto", date(2026, 12, 10), "Cek foto: kemungkinan Busuk daun (82%)", "a.jpg"),
           Entry(2, 1, "siram", date(2026, 12, 9), "", None),
           Entry(3, 1, "catatan", date(2026, 12, 8), "daun bawah menguning", None)]


def test_prompt_contains_profile_entries_photo_check_and_numbered_chunks():
    p = build_prompt("kenapa daunnya kuning?", [C1, C2], plant(), ENTRIES)
    assert "Tomat" in p and "kenapa daunnya kuning?" in p
    assert "[1] Tomat — Menyiram: siram pagi." in p and "[2] Tomat — Memupuk" in p
    assert "daun bawah menguning" in p and "8 Des 2026" in p
    assert "Hasil cek foto terakhir" in p and "Busuk daun (82%)" in p


def test_prompt_limits_entries_to_five():
    many = [Entry(i, 1, "catatan", date(2026, 12, i), f"catatan-{i}", None) for i in range(1, 9)]
    p = build_prompt("q", [C1], None, many)
    assert sum(f"catatan-{i}" in p for i in range(1, 9)) == 5


@pytest.mark.parametrize("q,expected", [
    ("Berapa dosis fungisida untuk tomat?", True),
    ("takaran pestisida per liter berapa ya", True),
    ("berapa ml insektisida untuk kutu daun", True),
    ("Berapa kali sehari menyiram cabai?", False),
    ("pupuk kompos berapa banyak?", False),
])
def test_is_dose_question(q, expected):
    assert is_dose_question(q) is expected


def test_pesticide_dose_question_uses_template():
    llm = FakeLLM()
    a = Assistant(FakeRetriever(), [llm], min_score=0.5).answer("Berapa dosis fungisida untuk tomat?")
    assert a.status == "dose" and "label" in a.text and "penyuluh" in a.text
    assert llm.prompts == []


def test_low_retrieval_score_returns_no_source():
    llm = FakeLLM()
    a = Assistant(FakeRetriever(score=0.3), [llm], min_score=0.5).answer("cara merawat kucing?")
    assert a.status == "no_source" and "belum punya sumber" in a.text and a.sources == ()
    assert llm.prompts == []


def test_answer_uses_plant_filter_and_sources_deduplicated():
    r = FakeRetriever()
    a = Assistant(r, [FakeLLM()], min_score=0.5, k=3).answer("kapan disiram?", plant(), ENTRIES)
    assert r.calls == ["tomat"]
    assert a.status == "ok" and a.brain == "palsu" and a.text == "Siram pagi [1]."
    assert a.sources == (S1, S2)


def test_second_brain_used_when_first_fails():
    a = Assistant(FakeRetriever(), [FakeLLM("satu", fail=True), FakeLLM("dua", reply="ok [1]")], 0.5).answer("q")
    assert a.status == "ok" and a.brain == "dua"


def test_answer_falls_back_when_llm_down():
    a = Assistant(FakeRetriever(), [FakeLLM(fail=True)], 0.5).answer("kapan disiram?")
    assert a.status == "fallback" and a.brain is None
    assert len(a.chunks) == 3 and "siram pagi" in a.text
    a2 = Assistant(FakeRetriever(), [], 0.5).answer("kapan disiram?")
    assert a2.status == "fallback"


# --- perbaikan dari review akhir ---

def mk(pid, name, aliases=()):
    from airbloom.kb import parse_plant
    return parse_plant(valid_raw() | {"id": pid, "local_name": name, "aliases": list(aliases)})


PLANTS = [mk("tomat", "Tomat"), mk("cabai", "Cabai", ["cabe"]), mk("sawi-hijau", "Sawi hijau", ["sawi"]),
          mk("pakcoy", "Pakcoy", ["sawi sendok"])]


@pytest.mark.parametrize("q", [
    "Tomatku kena busuk daun, fungisidanya brp ml per liter?",
    "Cabaiku banyak kutu kebul, seberapa banyak insektisida yang harus disemprot?",
    "Tomat kena hawar daun, mankozeb takarannya berapa?",
    "dosisnya obat semprot untuk ulat berapa?",
])
def test_dose_question_variants(q):
    assert is_dose_question(q)


def test_llm_answer_with_dose_numbers_is_replaced():
    llm = FakeLLM(reply="Semprot fungisida 2 ml per liter air [1].")
    a = Assistant(FakeRetriever(), [llm], 0.5).answer("Bagaimana mengatasi busuk daun tomat?")
    assert a.status == "dose" and "ml" not in a.text


def test_normal_numbers_in_answer_are_kept():
    llm = FakeLLM(reply="Siram 1-2 kali sehari, pot minimal 35 cm, tambah 2-3 genggam kompos [1].")
    assert Assistant(FakeRetriever(), [llm], 0.5).answer("kapan disiram?").status == "ok"


def test_pollution_question_uses_template():
    llm = FakeLLM()
    a = Assistant(FakeRetriever(), [llm], 0.5).answer("Apakah lidah mertua bisa menyerap polusi udara di kamar?")
    assert a.status == "pollution" and "ISPU" in a.text and llm.prompts == []


def test_general_question_without_plant_name_asks_for_plant():
    llm, r = FakeLLM(), FakeRetriever()
    a = Assistant(r, [llm], 0.5, plants=PLANTS).answer("Bagaimana cara merawat kucing yang sakit?")
    assert a.status == "no_source" and "pilih tanaman" in a.text
    assert llm.prompts == [] and r.calls == []


@pytest.mark.parametrize("q,pid", [("Cabaiku daunnya keriting", "cabai"), ("kapan cabe dipanen?", "cabai"),
                                   ("sawi sendok disiram kapan?", "pakcoy"), ("sawi hijau dipupuk apa?", "sawi-hijau")])
def test_plant_named_in_question_is_used(q, pid):
    r = FakeRetriever()
    Assistant(r, [FakeLLM()], 0.5, plants=PLANTS).answer(q)
    assert r.calls == [pid]


def test_named_plant_overrides_selected_plant_and_drops_its_notes():
    r, llm = FakeRetriever(), FakeLLM()
    Assistant(r, [llm], 0.5, plants=PLANTS).answer("kapan cabai disiram?", PLANTS[0], ENTRIES)
    assert r.calls == ["cabai"]
    assert "daun bawah menguning" not in llm.prompts[0][1]


def test_selected_plant_used_when_question_names_none():
    r = FakeRetriever()
    Assistant(r, [FakeLLM()], 0.5, plants=PLANTS).answer("kenapa daunnya kuning?", PLANTS[0], ENTRIES)
    assert r.calls == ["tomat"]
