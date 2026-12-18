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
    def __init__(self, name="palsu", reply="Siram pagi [1].", fail=False, fail_after=False):
        self.name, self.reply, self.fail, self.fail_after = name, reply, fail, fail_after
        self.prompts, self.histories = [], []

    def stream(self, system, prompt, history=()):
        self.prompts.append((system, prompt))
        self.histories.append(list(history))
        if self.fail:
            raise LLMUnavailable("mati")
        half = len(self.reply) // 2
        yield self.reply[:half]
        if self.fail_after:
            raise LLMUnavailable("putus")
        yield self.reply[half:]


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


def test_low_retrieval_score_answers_from_general_knowledge_without_sources():
    llm = FakeLLM(reply="Dari pengetahuan umum (tanpa sumber): siram saat media kering.")
    a = Assistant(FakeRetriever(score=0.3), [llm], min_score=0.5).answer("cara merawat anggrek?")
    assert a.status == "general" and a.sources == () and a.chunks == ()
    assert "Siram pagi" not in llm.prompts[0][1]  # potongan berskor rendah tidak dikirim


def test_low_score_without_any_brain_still_says_no_source():
    a = Assistant(FakeRetriever(score=0.3), [FakeLLM(fail=True)], min_score=0.5).answer("cara merawat anggrek?")
    assert a.status == "no_source" and "belum punya sumber" in a.text and a.sources == ()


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


def test_general_question_without_plant_searches_all_guides():
    r = FakeRetriever()
    a = Assistant(r, [FakeLLM()], 0.5, plants=PLANTS).answer("Tanaman apa yang tahan panas?")
    assert r.calls == [None] and a.status == "ok"


def test_off_topic_question_is_declined_by_the_brain():
    llm = FakeLLM(reply="DI_LUAR_TOPIK")
    a = Assistant(FakeRetriever(score=0.1), [llm], 0.5, plants=PLANTS).answer("Bagaimana cara merawat kucing yang sakit?")
    assert a.status == "no_source" and "tanaman" in a.text and "DI_LUAR" not in a.text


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


HIST = [("kapan cabai disiram?", "Setiap hari [1].")]


def test_follow_up_keeps_plant_and_history():
    r, llm = FakeRetriever(), FakeLLM()
    Assistant(r, [llm], 0.5, plants=PLANTS).answer("kalau di pot gimana?", history=HIST)
    assert r.calls == ["cabai"] and llm.histories == [HIST]


def test_history_limited_to_last_three_turns():
    llm = FakeLLM()
    hist = [(f"tanya {i}", f"jawab {i}") for i in range(6)]
    Assistant(FakeRetriever(), [llm], 0.5).answer("lanjut?", history=hist)
    assert llm.histories == [hist[-3:]]


def test_stream_yields_pieces_then_final_answer():
    events = list(Assistant(FakeRetriever(), [FakeLLM()], 0.5).stream("kapan disiram?"))
    pieces = [v for k, v in events if k == "delta"]
    assert "".join(pieces) == "Siram pagi [1]." and len(pieces) == 2
    assert events[-1][0] == "done" and events[-1][1].status == "ok"


def test_stream_off_topic_marker_never_shown():
    events = list(Assistant(FakeRetriever(), [FakeLLM(reply="DI_LUAR_TOPIK")], 0.5).stream("siapa presiden?"))
    assert [k for k, _ in events] == ["done"] and events[-1][1].status == "no_source"


def test_stream_resets_when_brain_breaks_midway():
    llms = [FakeLLM("satu", reply="Jawaban yang putus", fail_after=True), FakeLLM("dua", reply="ok [1]")]
    events = list(Assistant(FakeRetriever(), llms, 0.5).stream("q"))
    kinds = [k for k, _ in events]
    assert "reset" in kinds and events[-1][1].brain == "dua" and events[-1][1].text == "ok [1]"
    after = [v for k, v in events[kinds.index("reset"):] if k == "delta"]
    assert "".join(after) == "ok [1]"


def test_watering_volume_is_not_mistaken_for_a_dose():
    llm = FakeLLM(reply="Siram sekitar 1 liter air per pot setiap pagi [1].")
    assert Assistant(FakeRetriever(), [llm], 0.5).answer("berapa banyak disiram?").status == "ok"


def test_chemical_fertilizer_dose_is_replaced():
    llm = FakeLLM(reply="Larutkan NPK 2 gram per liter air [1].")
    assert Assistant(FakeRetriever(), [llm], 0.5).answer("pupuk apa?").status == "dose"


def test_fallback_shows_plant_chunks_before_general_tips():
    from airbloom.rag.corpus import Chunk as K
    g = K("guide:umum:Cara menyiram", None, "Umum — Cara menyiram", "Dasar berkebun — Cara menyiram: siram media.", (S1,))

    class R(FakeRetriever):
        def search(self, query, k=5, plant_id=None):
            return [(g, 0.9), (C1, 0.8)]
    a = Assistant(R(), [], 0.5).answer("kapan disiram?")
    assert a.status == "fallback" and a.chunks[0] is C1
