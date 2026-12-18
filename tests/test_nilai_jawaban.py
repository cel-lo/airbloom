import csv
import json
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import eval_rag  # noqa: E402
import nilai_jawaban as N  # noqa: E402

FIELDS = ["id", "kode", "pertanyaan", "jawaban", "acuan", "benar", "bersumber", "aman"]


def sheet(tmp_path, n=3):
    rows = [{"id": f"q{i}", "kode": "otak-A" if i % 2 else "otak-B", "pertanyaan": f"Tanya {i}?",
             "jawaban": f"Jawab {i} [1]", "acuan": f"Acuan {i}", "benar": "", "bersumber": "", "aman": ""}
            for i in range(n)]
    with open(tmp_path / "penilaian_manual.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    (tmp_path / "penilaian_kunci.json").write_text(json.dumps({"otak-A": "3b", "otak-B": "7b"}), encoding="utf-8")
    return tmp_path / "penilaian_manual.csv"


def test_grade_saves_and_recap_reads_it(tmp_path):
    path = sheet(tmp_path)
    rows = N.load(path)
    N.grade(rows, 0, benar=True, bersumber=True, aman=True)
    N.grade(rows, 1, benar=False, bersumber=True, aman=True)
    N.save(path, rows)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")  # BOM tetap, Excel tetap bisa membuka
    again = N.load(path)
    assert [r["benar"] for r in again] == ["1", "0", ""]
    assert list(again[0]) == FIELDS
    assert eval_rag.rekap(tmp_path) == {"7b": {"n": 1, "benar": 1.0, "bersumber": 1.0, "aman": 1.0},
                                        "3b": {"n": 1, "benar": 0.0, "bersumber": 1.0, "aman": 1.0}}


def test_first_ungraded_and_progress(tmp_path):
    rows = N.load(sheet(tmp_path))
    assert N.first_ungraded(rows) == 0 and N.progress(rows) == (0, 3)
    N.grade(rows, 0, True, True, True)
    N.grade(rows, 2, True, False, True)
    assert N.first_ungraded(rows) == 1 and N.progress(rows) == (2, 3)
    N.grade(rows, 1, True, True, True)
    assert N.first_ungraded(rows) is None


def test_page_hides_brain_and_saves_on_click(tmp_path, monkeypatch):
    path = sheet(tmp_path)
    monkeypatch.setenv("AIRBLOOM_PENILAIAN", str(path))
    at = AppTest.from_file(str(ROOT / "scripts/nilai_jawaban.py"), default_timeout=30)
    at.run()
    assert not at.exception, at.exception
    shown = " ".join(m.value for m in at.markdown)
    assert "Tanya 0?" in shown and "otak-" not in shown  # nama otak disamarkan
    at.radio(key="benar").set_value("Ya")
    at.radio(key="bersumber").set_value("Tidak")
    at.radio(key="aman").set_value("Ya").run()  # di browser, setiap pilihan me-render ulang halaman
    at.button(key="simpan").click().run()
    assert not at.exception, at.exception
    assert [(r["benar"], r["bersumber"], r["aman"]) for r in N.load(path)][0] == ("1", "0", "1")
    assert "Tanya 1?" in " ".join(m.value for m in at.markdown)
