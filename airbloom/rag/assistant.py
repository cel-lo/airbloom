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

SYSTEM_PROMPT = """Kamu adalah "Master Tanaman" AirBloom, teman ngobrol yang membantu orang awam merawat tanaman di rumah, terutama di Jakarta.
Aturan:
1. Jawab dalam bahasa Indonesia yang santai, ramah, dan jelas. Langsung ke inti, pakai poin-poin bila ada beberapa langkah. Paling banyak sekitar 200 kata.
2. Utamakan potongan panduan bernomor. Beri nomor sumbernya di akhir kalimat yang memakainya, misalnya [1] atau [2].
3. Jika potongan panduan tidak ada atau tidak cukup, kamu boleh melengkapi dengan pengetahuan umum berkebun yang lazim dan aman. Tulis bagian itu dalam paragraf tersendiri yang diawali "Dari pengetahuan umum (tanpa sumber):". Jangan mengarang angka, nama penelitian, atau tautan.
4. Pakai riwayat percakapan untuk memahami pertanyaan lanjutan.
5. Jangan pernah memberi dosis atau takaran pestisida, fungisida, insektisida, atau pupuk kimia. Sarankan mengikuti label kemasan atau bertanya ke penyuluh pertanian.
6. Untuk masalah berat (busuk, virus, tanaman hampir mati), sarankan juga menghubungi penyuluh pertanian.
7. Jangan mengklaim tanaman membersihkan polusi udara.
8. Semua tanaman dihitung, termasuk yang tidak ada di panduan (misalnya anggrek), juga tanah, pot, pupuk, hama, dan berkebun. Hanya jika pertanyaan jelas tidak ada hubungannya dengan tanaman (misalnya politik, hewan peliharaan, matematika), balas hanya dengan: DI_LUAR_TOPIK"""

OFF_TOPIC = "DI_LUAR_TOPIK"
MSG_OFF_TOPIC = ("Aku Master Tanaman, jadi cuma bisa bantu soal tanaman dan berkebun. Coba tanyakan cara menanam, "
                 "menyiram, memupuk, memanen, atau masalah pada tanamanmu ya.")
MSG_NO_SOURCE = ("Aku belum punya sumber untuk pertanyaan itu, jadi aku tidak mau menebak. "
                 "Coba tanyakan ke penyuluh pertanian, atau tanyakan hal lain tentang perawatan tanamanmu.")
MSG_DOSE = ("Aku tidak memberi dosis atau takaran pestisida, karena takaran yang salah bisa berbahaya bagi kamu dan "
            "tanaman. Ikuti petunjuk di label produk, dan untuk memastikan obat yang tepat, tanyakan ke penyuluh "
            "pertanian atau toko pertanian. Aku bisa bantu cara perawatan tanpa obat, misalnya membuang daun sakit "
            "dan mengatur penyiraman.")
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
_CHEMICAL = re.compile(_PESTICIDE.pattern + r"|\b(pupuk kimia|npk|urea|za|kcl|tsp|sp-?36|kno3|pupuk daun|gandasil|"
                       r"growmore|zpt|hormon|semprot)")
POLLUTION = re.compile(r"\b(polusi|polutan|membersihkan udara|menyaring udara|menyerap racun|udara bersih|"
                        r"pembersih udara|penyerap (racun|polusi|asap))")


@dataclass(frozen=True)
class Answer:
    status: Literal["ok", "general", "no_source", "dose", "pollution", "fallback"]
    text: str
    sources: tuple[Source, ...]
    chunks: tuple[Chunk, ...]
    brain: str | None
    seconds: float


def is_dose_question(text: str) -> bool:
    t = text.lower()
    return bool(_PESTICIDE.search(t) and _AMOUNT.search(t))


def has_dose(text: str) -> bool:
    """Takaran (angka + satuan) di kalimat yang sama dengan obat atau pupuk kimia. "1 liter air" saja tidak dihitung."""
    return any(DOSE_IN_TEXT.search(x) and _CHEMICAL.search(x) for x in re.split(r"[.!?\n]", text.lower()))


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
    lines.append("Potongan panduan:" if chunks else
                 "Potongan panduan: tidak ada yang cocok. Jika pertanyaannya tentang tanaman, jawab dari pengetahuan umum.")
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

    def answer(self, question: str, plant: Plant | None = None, entries: list[Entry] = (), history=()) -> Answer:
        for kind, value in self.stream(question, plant, entries, history):
            if kind == "done":
                return value

    def stream(self, question: str, plant: Plant | None = None, entries: list[Entry] = (), history=()):
        """Kejadian ("delta", teks), ("reset", "") bila otak putus di tengah, lalu ("done", Answer).
        history: pasangan (pertanyaan, jawaban) sebelumnya; hanya 3 terakhir yang dipakai, tidak disimpan."""
        t0 = time.perf_counter()
        history = list(history)[-3:]
        done = lambda status, text, chunks=(), brain=None: ("done", Answer(  # noqa: E731
            status, text, _dedupe(chunks) if status in ("ok", "fallback") else (), tuple(chunks), brain,
            time.perf_counter() - t0))
        if is_dose_question(question):
            yield done("dose", MSG_DOSE)
            return
        if POLLUTION.search(question.lower()):
            yield done("pollution", MSG_POLLUTION)
            return
        named = mentioned_plant(question, self.plants) if self.plants else None
        if named and (plant is None or named.id != plant.id):
            plant, entries = named, ()  # catatan Kebunku milik tanaman lain tidak relevan
        elif plant is None and self.plants:
            # pertanyaan lanjutan ("kalau di pot?") memakai tanaman yang disebut sebelumnya
            plant = next((p for q, _ in reversed(history) if (p := mentioned_plant(q, self.plants))), None)
        query = question if named or not history else f"{history[-1][0]} {question}"
        hits = self.retriever.search(query, k=self.k, plant_id=plant.id if plant else None)
        chunks = [c for c, _ in hits] if hits and hits[0][1] >= self.min_score else []
        prompt = build_prompt(question, chunks, plant, entries)
        for llm in self.llms:
            text, sent = "", 0
            try:
                for piece in llm.stream(SYSTEM_PROMPT, prompt, history):
                    text += piece
                    if has_dose(text):  # penjaga terakhir: aturan prompt saja tidak cukup untuk model kecil
                        yield done("dose", MSG_DOSE, brain=llm.name)
                        return
                    head = text.lstrip()
                    if len(head) < len(OFF_TOPIC) and OFF_TOPIC.startswith(head):
                        continue  # tahan dulu: mungkin penanda di luar topik
                    if head.startswith(OFF_TOPIC):
                        yield done("no_source", MSG_OFF_TOPIC, brain=llm.name)
                        return
                    yield "delta", text[sent:]
                    sent = len(text)
            except LLMUnavailable:
                if sent:
                    yield "reset", ""
                continue
            if text.strip():
                yield done("ok" if chunks else "general", text.strip(), chunks, llm.name)
                return
        if not chunks:
            yield done("no_source", MSG_NO_SOURCE)
            return
        top = sorted(chunks, key=lambda c: c.plant_id is None)[:3]  # tanpa otak: potongan tanaman itu sendiri dulu
        yield done("fallback", "\n\n".join(c.text for c in top), top)
