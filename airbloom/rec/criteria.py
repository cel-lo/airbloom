"""Kriteria rekomendasi: skema tetap, pembaca kata kunci (baseline), dan pembaca LLM."""
import json
import re
import time
from dataclasses import dataclass, fields

from airbloom.kb import LIGHTS, LOCATIONS
from airbloom.rag.llm import LLMUnavailable

TIMES = ("sedikit", "sedang", "banyak")
GOALS = ("pangan", "hias", "keduanya")
FIELDS = ("location", "light", "time", "goal", "hot", "quick_harvest")
REQUIRED = ("location", "light")
_ALLOWED = {"location": tuple(LOCATIONS), "light": tuple(LIGHTS), "time": TIMES, "goal": GOALS}

_OR = " / ".join
SYSTEM_PROMPT = f"""Ubah cerita pengguna tentang tempat menanamnya menjadi satu objek JSON. Setiap kunci berisi SATU nilai (bukan daftar) atau null:
- "location": {_OR(LOCATIONS)} (pot_balkon = pot di balkon/teras, pekarangan = halaman/tanah, dalam_ruang = di dalam ruangan)
- "light": {_OR(LIGHTS)} (rendah = teduh/gelap, sedang = terang tapi tidak kena matahari langsung, tinggi = matahari langsung)
- "time": {_OR(TIMES)} (waktu luang untuk merawat; sibuk/sering pergi = sedikit)
- "goal": {_OR(GOALS)} (pangan = sayur/bumbu/buah untuk dimakan, hias = tanaman hias)
- "hot": true / false (tempatnya panas)
- "quick_harvest": true / false (ingin cepat panen)
Isi null untuk hal yang tidak disebut pengguna. Jangan menebak.
Contoh: cerita "teras rumah kena matahari langsung, mau bunga" dijawab
{{"location": "pot_balkon", "light": "tinggi", "time": null, "goal": "hias", "hot": null, "quick_harvest": null}}
Balas hanya dengan JSON."""


@dataclass(frozen=True)
class Criteria:
    location: str | None = None
    light: str | None = None
    time: str | None = None
    goal: str | None = None
    hot: bool | None = None
    quick_harvest: bool | None = None


@dataclass(frozen=True)
class Extraction:
    criteria: Criteria
    brain: str
    seconds: float
    invalid: tuple[str, ...]


def _ok(field: str, value) -> bool:
    if field in _ALLOWED:
        return isinstance(value, str) and value in _ALLOWED[field]
    return isinstance(value, bool)


def validate_criteria(raw: dict) -> tuple[Criteria, tuple[str, ...]]:
    kept, invalid = {}, []
    for f in FIELDS:
        value = raw.get(f)
        if isinstance(value, list) and len(value) == 1:  # model kecil kadang membungkus nilai dalam daftar
            value = value[0]
        if f not in _ALLOWED and isinstance(value, str) and value.lower() in ("true", "false"):
            value = value.lower() == "true"
        if value is None:
            continue
        if _ok(f, value):
            kept[f] = value
        else:
            invalid.append(f)
    return Criteria(**kept), tuple(invalid)


def missing_required(c: Criteria) -> list[str]:
    return [f for f in REQUIRED if getattr(c, f) is None]


_NOT = r"\b(tidak|nggak|ngga|gak|ga|tak|kurang|jarang)\b"  # \b: "ga" jangan cocok di "bunga"/"juga"
_RULES = {  # urutan penting: pola pertama yang cocok menang
    "location": [("dalam_ruang", r"\b(kamar|kantor|meja|ruang|lobi|dapur|dalam rumah|indoor)"),
                 ("pot_balkon", r"\b(balkon|teras|pot|kos(an|ku)?\b|apartemen|rumah susun)"),
                 ("pekarangan", r"\b(halaman|pekarangan|kebun|lahan|tanah)")],
    "light": [("sedang", rf"{_NOT}( kena)?( matahari)? langsung|terang|setengah teduh|matahari pagi"),
              ("rendah", rf"{_NOT} (ada |kena )?(sinar )?matahari|gelap|teduh|cuma kena lampu"),
              ("tinggi", r"matahari|terik|panas siang")],
    "time": [("sedikit", rf"sibuk|jarang (di rumah|sempat)|sering (pergi|dinas)|{_NOT} ribet|gampang|mudah|"
                         rf"{_NOT} tiap hari|ditinggal|waktu luang\w* sedikit"),
             ("sedang", r"waktu luang\w* (lumayan|cukup|sedang)"),
             ("banyak", r"waktu luang\w* banyak|tiap hari (aku )?sempat|rajin|santai")],
    "hot": [(False, rf"{_NOT} (terlalu )?(terik|panas)"), (True, r"panas|terik")],
    "quick_harvest": [(True, r"ce?pe?a?t (di)?panen|kurang dari (dua|2|satu|1|sebulan) bulan")],
}
_FOOD = r"sayur|panen|masak|bumbu|dimakan|dipetik|herbal|cabe|cabai|tomat|stroberi|kentang|jagung|umbi|buah"
_DECOR = r"hias|bunga|cantik|dekorasi|tanaman hijau"


def keyword_criteria(text: str) -> Criteria:
    t = text.casefold()
    found = {}
    for field, rules in _RULES.items():
        for value, pattern in rules:
            if re.search(pattern, t):
                found[field] = value
                break
    food, decor = bool(re.search(_FOOD, t)), bool(re.search(_DECOR, t))
    if food or decor:
        found["goal"] = "keduanya" if food and decor else ("pangan" if food else "hias")
    return Criteria(**found)


def _parse(reply: str) -> dict | None:
    m = re.search(r"\{.*\}", reply or "", re.DOTALL)
    if not m:
        return None
    try:
        raw = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return raw if isinstance(raw, dict) else None


def extract_criteria(text: str, llms: list) -> Extraction:
    for llm in llms:
        start = time.perf_counter()
        try:
            raw = _parse(llm.generate(SYSTEM_PROMPT, f"Cerita pengguna:\n{text}"))
        except LLMUnavailable:
            continue
        if raw is None:  # jawaban tak terbaca: jangan kirim cerita ke otak berikutnya (mis. Gemini)
            break
        criteria, invalid = validate_criteria(raw)
        return Extraction(criteria, llm.name, time.perf_counter() - start, invalid)
    start = time.perf_counter()
    return Extraction(keyword_criteria(text), "kata-kunci", time.perf_counter() - start, ())


assert [f.name for f in fields(Criteria)] == list(FIELDS)
