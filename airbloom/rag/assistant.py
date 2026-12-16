"""Master tanaman: menyusun jawaban dari potongan panduan, profil tanaman, dan catatan Kebunku."""
import re
import time
from dataclasses import dataclass
from typing import Literal

from airbloom.garden import Entry
from airbloom.kb import LIGHTS, Plant, Source
from airbloom.rag.corpus import Chunk
from airbloom.rag.llm import LLMUnavailable
from airbloom.reminders import format_date

SYSTEM_PROMPT = """Kamu adalah "master tanaman" AirBloom yang membantu orang awam merawat tanaman di Jakarta.
Aturan:
1. Jawab dalam bahasa Indonesia sederhana, ramah, paling banyak sekitar 150 kata.
2. Gunakan HANYA informasi dari potongan panduan bernomor yang diberikan. Jangan menambah fakta dari luar.
3. Sebutkan nomor sumber di akhir kalimat yang memakainya, misalnya [1] atau [2].
4. Jika potongan panduan tidak menjawab pertanyaan, katakan terus terang bahwa kamu belum tahu dan sarankan bertanya ke penyuluh pertanian.
5. Jangan pernah memberi dosis atau takaran pestisida, fungisida, atau insektisida.
6. Untuk masalah berat (busuk daun, virus, tanaman hampir mati), sarankan menghubungi penyuluh pertanian.
7. Jangan mengklaim tanaman membersihkan polusi udara."""

MSG_NO_SOURCE = ("Aku belum punya sumber untuk pertanyaan itu, jadi aku tidak mau menebak. "
                 "Coba tanyakan ke penyuluh pertanian, atau tanyakan hal lain tentang perawatan tanamanmu.")
MSG_DOSE = ("Aku tidak memberi dosis atau takaran pestisida, karena takaran yang salah bisa berbahaya bagi kamu dan "
            "tanaman. Ikuti petunjuk di label produk, dan untuk memastikan obat yang tepat, tanyakan ke penyuluh "
            "pertanian atau toko pertanian. Aku bisa bantu cara perawatan tanpa obat, misalnya membuang daun sakit "
            "dan mengatur penyiraman.")
MSG_NO_PLANT = ("Tanaman apa yang kamu maksud? Sebutkan namanya di pertanyaan, atau pilih tanaman dari Kebunku "
                "di atas. Aku hanya menjawab tentang tanaman yang ada di panduan AirBloom.")
MSG_POLLUTION = ("Panduan AirBloom tidak memuat bukti bahwa tanaman bisa membersihkan polusi udara, jadi aku tidak "
                 "mengklaimnya. Tanaman tetap bisa kamu rawat untuk keindahan dan hasil panennya. Untuk kualitas "
                 "udara, pantau informasi ISPU resmi.")
# Tanpa \b di akhir supaya akhiran -nya/-ku ikut tertangkap (fungisidanya, takarannya).
_PESTICIDE = re.compile(r"\b(pestisida|fungisida|insektisida|herbisida|bakterisida|akarisida|racun|obat semprot|"
                        r"obat hama|obat jamur|mankozeb|mancozeb|abamektin|imidakloprid|klorpirifos|deltametrin|"
                        r"profenofos|propineb|dithane|decis|curacron|antracol|confidor)")
_AMOUNT = re.compile(r"\b(dosis|takaran|berapa|seberapa|brp|ml|cc|liter|gram|sendok|tutup|campur|konsentrasi)")
# Angka + satuan takaran di jawaban. Korpus tidak memuat pola ini sama sekali, jadi pasti bukan dari sumber.
DOSE_IN_TEXT = re.compile(r"\d+([.,]\d+)?\s*(ml|mililiter|gram|gr|g|liter|l|cc|sendok|tutup)\b", re.IGNORECASE)
_POLLUTION = re.compile(r"\b(polusi|polutan|membersihkan udara|menyaring udara|menyerap racun|udara bersih|"
                        r"pembersih udara|penyerap (racun|polusi|asap))")


@dataclass(frozen=True)
class Answer:
    status: Literal["ok", "no_source", "dose", "pollution", "fallback"]
    text: str
    sources: tuple[Source, ...]
    chunks: tuple[Chunk, ...]
    brain: str | None
    seconds: float


def is_dose_question(text: str) -> bool:
    t = text.lower()
    return bool(_PESTICIDE.search(t) and _AMOUNT.search(t))


def mentioned_plant(question: str, plants) -> Plant | None:
    """Tanaman pertama yang disebut di pertanyaan (nama, id, atau alias; boleh berakhiran -ku/-mu/-nya)."""
    q = question.casefold()
    best = None
    for p in plants:
        for name in {p.local_name, p.id.replace("-", " "), *p.aliases}:
            m = re.search(r"\b" + re.escape(name.casefold()) + r"(ku|mu|nya)?\b", q)
            if m and (best is None or (m.start(), -len(name)) < best[0]):
                best = ((m.start(), -len(name)), p)
    return best[1] if best else None


def _profile(plant: Plant) -> str:
    parts = [f"{plant.local_name} ({plant.scientific_name})"]
    if plant.water_interval_days:
        parts.append(f"jadwal siram sekitar tiap {plant.water_interval_days} hari")
    parts.append("cahaya: " + ", ".join(LIGHTS[l] for l in plant.lights))
    if plant.common_problems:
        parts.append("masalah umum: " + ", ".join(plant.common_problems))
    return "; ".join(parts)


def build_prompt(question: str, chunks: list[Chunk], plant: Plant | None, entries) -> str:
    lines = []
    if plant:
        lines.append(f"Tanaman pengguna: {_profile(plant)}.")
    entries = list(entries)
    photo = next((e for e in entries if e.kind == "cek_foto"), None)
    if photo:
        lines.append(f"Hasil cek foto terakhir ({format_date(photo.on)}): {photo.note}")
    recent = [e for e in entries if e.kind != "cek_foto"][:5]
    if recent:
        lines.append("Catatan terakhir pengguna:")
        lines += [f"- {format_date(e.on)}: {e.kind}" + (f", {e.note}" if e.note else "") for e in recent]
    lines.append("")
    lines.append("Potongan panduan:")
    lines += [f"[{i}] {c.text}" for i, c in enumerate(chunks, start=1)]
    lines += ["", f"Pertanyaan: {question}"]
    return "\n".join(lines)


def _dedupe(chunks) -> tuple[Source, ...]:
    seen = {}
    for c in chunks:
        for s in c.sources:
            seen.setdefault(s.url, s)
    return tuple(seen.values())


class Assistant:
    def __init__(self, retriever, llms: list, min_score: float, k: int = 4, plants=()):
        """plants: katalog untuk mengenali nama tanaman di pertanyaan; kosong = tidak dicek (tes unit)."""
        self.retriever, self.llms, self.min_score, self.k = retriever, list(llms), min_score, k
        self.plants = list(plants)

    def answer(self, question: str, plant: Plant | None = None, entries: list[Entry] = ()) -> Answer:
        t0 = time.perf_counter()
        done = lambda status, text, chunks=(), brain=None: Answer(  # noqa: E731
            status, text, _dedupe(chunks) if status in ("ok", "fallback") else (), tuple(chunks), brain,
            time.perf_counter() - t0)
        if is_dose_question(question):
            return done("dose", MSG_DOSE)
        if _POLLUTION.search(question.lower()):
            return done("pollution", MSG_POLLUTION)
        if self.plants:
            named = mentioned_plant(question, self.plants)
            if named and (plant is None or named.id != plant.id):
                plant, entries = named, ()  # catatan Kebunku milik tanaman lain tidak relevan
            if plant is None:
                return done("no_source", MSG_NO_PLANT)
        hits = self.retriever.search(question, k=self.k, plant_id=plant.id if plant else None)
        if not hits or hits[0][1] < self.min_score:
            return done("no_source", MSG_NO_SOURCE)
        chunks = [c for c, _ in hits]
        prompt = build_prompt(question, chunks, plant, entries)
        for llm in self.llms:
            try:
                text = llm.generate(SYSTEM_PROMPT, prompt)
                if DOSE_IN_TEXT.search(text):  # penjaga terakhir: aturan prompt saja tidak cukup untuk model kecil
                    return done("dose", MSG_DOSE, brain=llm.name)
                return done("ok", text, chunks, llm.name)
            except LLMUnavailable:
                continue
        top = chunks[:3]
        return done("fallback", "\n\n".join(c.text for c in top), top)
