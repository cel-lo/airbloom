"""Alasan rekomendasi: templat dari fakta yang cocok, atau kalimat LLM yang lolos penjaga fakta."""
import json
import re

from airbloom.rag.assistant import POLLUTION
from airbloom.rag.llm import LLMUnavailable
from airbloom.rec.rank import Scored

SYSTEM_PROMPT = """Kamu menulis alasan singkat kenapa sebuah tanaman cocok untuk pengguna AirBloom.
Untuk setiap tanaman, tulis satu kalimat ramah dalam bahasa Indonesia sederhana, HANYA dari fakta yang diberikan.
Jangan menambah fakta, angka, dosis, atau klaim bahwa tanaman membersihkan udara.
Balas hanya dengan JSON: {"<id>": "<kalimat>", ...}"""
_NUMBER = re.compile(r"\d+")
# (pola, kata fakta yang wajib ada): klaim yang hanya boleh muncul jika ada di fakta tanaman itu
_RISKY = [
    (r"\b(di)?siram|menyiram|pupuk|semprot|pangkas|obat|dosis|vitamin|gizi|zat|sehat|kesehatan", None),
    (r"\b(satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|sebelas|belas|puluh|seminggu|sebulan|"
     r"sehari|minggu|bulan|tahun)\b", None),
    (r"panas", "panas"),
    (r"panen", "panen"),
    (r"\b(mudah|gampang|praktis)|perawatan\w* (yang )?(sedikit|ringan|minim)", "mudah"),
    (r"terang", "terang"),  # cahaya harus tingkat yang sama dengan fakta
    (r"teduh|gelap", "teduh"),
    (r"matahari", "matahari"),
]


def template_reason(s: Scored) -> str:
    r = list(s.reasons)
    joined = r[0] if len(r) == 1 else f"{', '.join(r[:-1])}{',' if len(r) > 2 else ''} dan {r[-1]}"
    return f"{s.plant.local_name} {joined}."


def _clean(text, facts: str) -> bool:
    return (isinstance(text, str) and 0 < len(text.strip()) <= 300
            and set(_NUMBER.findall(text)) <= set(_NUMBER.findall(facts))
            and "; " not in text  # hanya menyalin daftar fakta, bukan kalimat
            and not any(re.search(pat, text.lower()) and (need is None or need not in facts) for pat, need in _RISKY)
            and not POLLUTION.search(text.lower()))


def _ask(items, llms) -> tuple[dict, str] | tuple[None, None]:
    prompt = ("\n".join(f"- {s.plant.id}: {s.plant.local_name} — {'; '.join(s.reasons)}" for s in items)
              + "\n\nKunci JSON harus id tanaman persis: " + ", ".join(f'"{s.plant.id}"' for s in items) + " (bukan nomor).")
    for llm in llms:
        try:
            m = re.search(r"\{.*\}", llm.generate(SYSTEM_PROMPT, prompt) or "", re.DOTALL)
            raw = json.loads(m.group(0)) if m else None
        except LLMUnavailable:
            continue
        except json.JSONDecodeError:
            break
        # jawaban tak terbaca: berhenti (pakai templat), jangan kirim ke otak berikutnya
        return (raw, llm.name) if isinstance(raw, dict) else (None, None)
    return None, None


def explain(items: tuple[Scored, ...], llms: list) -> tuple[dict[str, str], str | None]:
    if not items:
        return {}, None
    raw, name = _ask(items, llms)
    reasons, used = {}, None
    for i, s in enumerate(items, 1):
        text = (raw or {}).get(s.plant.id, (raw or {}).get(str(i)))  # model kadang memakai nomor urut
        if _clean(text, "; ".join(s.reasons)):
            reasons[s.plant.id], used = text.strip(), name
        else:
            reasons[s.plant.id] = template_reason(s)
    return reasons, used
