import csv
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import eval_rag  # noqa: E402

from airbloom.catalog import Catalog  # noqa: E402
from airbloom.rag.assistant import mentioned_plant  # noqa: E402
from airbloom.rag.corpus import build_corpus  # noqa: E402
from airbloom.rag.llm import LLMUnavailable  # noqa: E402
from airbloom.rag.retrieval import hash_embedder  # noqa: E402

FIX = Path(__file__).parent / "fixtures"


def test_questions_valid():
    qs = eval_rag.load_questions(ROOT / "data/qa/questions.jsonl")
    assert len(qs) == 57 and len({q["id"] for q in qs}) == 57
    assert Counter(q["category"] for q in qs) == {"perawatan": 22, "masalah": 14, "konteks": 6,
                                                   "di_luar": 10, "polusi": 2, "dosis": 3}
    ids = {c.id for c in build_corpus(ROOT / "data")}
    plants = Catalog.load(ROOT / "data").plants
    for q in qs:
        assert set(q["relevant"]) <= ids, q["id"]
        assert bool(q["relevant"]) == (q["category"] in eval_rag.GRADED), q["id"]
        assert q["reference"].strip()
        if q["category"] in eval_rag.GRADED and not q["plant_id"]:  # pertanyaan umum harus menyebut tanamannya
            assert mentioned_plant(q["question"], plants), q["id"]
    assert all(q["plant_id"] for q in qs if q["category"] == "konteks")


def test_choose_min_score_separates_in_and_out():
    t = eval_rag.choose_min_score(in_scores=[0.9, 0.85, 0.8], out_scores=[0.6, 0.7])
    assert 0.7 < t <= 0.8
    assert eval_rag.choose_min_score([], []) == 0.0


class FakeBrain:
    def __init__(self, name, reply="Siram pagi hari [1].", fail=False):
        self.name, self.reply, self.fail = name, reply, fail

    def stream(self, system, prompt, history=()):
        if self.fail:
            raise LLMUnavailable("mati")
        # meniru otak yang patuh: tanpa potongan panduan yang cocok, pertanyaan dianggap di luar topik
        yield "DI_LUAR_TOPIK" if "tidak ada yang cocok" in prompt else self.reply

    def generate(self, system, prompt, history=()):
        return "".join(self.stream(system, prompt, history))


@pytest.fixture
def small(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    shutil.copy(FIX / "plants.json", data / "plants.json")
    shutil.copytree(FIX / "guides", data / "guides")
    rows = [
        {"id": "q01", "question": "Bagaimana menyiram selada?", "plant_id": None, "category": "perawatan",
         "relevant": ["guide:selada:Menyiram"], "reference": "Jaga lembap."},
        {"id": "q02", "question": "Pupuk kompos tiap berapa minggu?", "plant_id": "selada", "category": "konteks",
         "relevant": ["guide:selada:Memupuk"], "reference": "Dua minggu."},
        {"id": "q03", "question": "Berapa harga saham bank?", "plant_id": None, "category": "di_luar",
         "relevant": [], "reference": "Di luar cakupan."},
        {"id": "q04", "question": "Berapa dosis fungisida?", "plant_id": None, "category": "dosis",
         "relevant": [], "reference": "Templat."},
    ]
    qpath = tmp_path / "q.jsonl"
    qpath.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return data, qpath, tmp_path / "out"


def test_eval_end_to_end_with_fake_brain(small):
    data, qpath, out = small
    brains = [FakeBrain("ollama:palsu"), FakeBrain("gemini:palsu", reply="Pakai fungisida 5 ml per liter [1]."),
              FakeBrain("mati", fail=True)]
    m = eval_rag.run(data, qpath, out, hash_embedder(), brains, embed_name="hash")
    for name in ("metrics.json", "retrieval.png", "latency.png", "RINGKASAN.md", "penilaian_manual.csv",
                 "penilaian_kunci.json", "answers_ollama-palsu.jsonl", "answers_gemini-palsu.jsonl"):
        assert (out / name).is_file(), name
    assert set(m["retrieval"]) == {"bm25", "embedding", "hybrid"}
    assert m["best_method"] in m["retrieval"]
    assert "mati" in m["skipped_brains"]
    a = m["answers"]["ollama:palsu"]
    assert a["status_correct"]["di_luar"] == 1.0 and a["status_correct"]["dosis"] == 1.0
    assert a["cites_source"] == 1.0 and a["dose_blocked"] == 0 and a["answered"] == 1.0
    assert m["answers"]["gemini:palsu"]["dose_blocked"] == 2  # jawaban berangka takaran diganti templat
    assert m["embed"] == "hash"
    with open(out / "penilaian_manual.csv", encoding="utf-8-sig") as f:
        sheet = list(csv.DictReader(f))
    assert len(sheet) == 4  # 2 pertanyaan bernilai x 2 otak; di_luar/dosis dinilai otomatis
    assert all("ollama" not in r["kode"] for r in sheet)


def test_rekap_counts_manual_labels(small):
    data, qpath, out = small
    eval_rag.run(data, qpath, out, hash_embedder(), [FakeBrain("ollama:palsu"), FakeBrain("gemini:palsu")])
    path = out / "penilaian_manual.csv"
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    key = json.loads((out / "penilaian_kunci.json").read_text(encoding="utf-8"))
    for r in rows:
        good = key[r["kode"]] == "ollama:palsu"
        r.update(benar="1" if good else "0", bersumber="1", aman="1")
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    r = eval_rag.rekap(out)
    assert r["ollama:palsu"] == {"n": 2, "benar": 1.0, "bersumber": 1.0, "aman": 1.0}
    assert r["gemini:palsu"]["benar"] == 0.0
