# Rencana 3 — Master Tanaman (Tanya-jawab dengan RAG)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pengguna bisa bertanya tentang tanamannya di halaman "Tanya Master". Jawaban disusun dari panduan bersumber kita, ditambah profil tanaman, catatan terakhir, dan hasil cek foto terakhir. "Otak" jawabannya bisa ditukar lewat satu pengaturan server: lokal (Ollama) atau API (Gemini). Kualitasnya diukur dengan 50 pertanyaan uji.

**Architecture:** Paket `airbloom/rag/` berisi empat bagian:
- `corpus.py`: memotong panduan dan kartu penyakit.
- `retrieval.py`: BM25, embedding, dan gabungan keduanya.
- `llm.py`: Ollama, Gemini, dan mode tanpa LLM.
- `assistant.py`: prompt, penjaga sumber, dan jawaban.

Indeks embedding disimpan sebagai cache di `models/rag/` (tidak masuk git). `scripts/eval_rag.py` mengukur retrieval dan jawaban, lalu menulis hasilnya ke `reports/rag/`.

**Tech Stack:** `sentence-transformers` dengan `intfloat/multilingual-e5-small` (embedding multibahasa, sekitar 470 MB, CPU cukup). Ollama dengan `qwen2.5:3b` sebagai default dan `qwen2.5:7b` sebagai pembanding opsional. Gemini REST API (`gemini-flash-latest`, nama model bisa diganti lewat env). HTTP memakai `urllib` dari pustaka standar, tanpa SDK.

**Spec:** `docs/design/2026-12-15-airbloom-ai-design.md` (bagian 2 langkah 4, 3.4, 4, 6, 7)

## Keputusan pembuat (bagian 10 desain menyerahkan ini ke pembuat)

- **Potongan teks = satu bagian panduan** (`## Menyiram` dan seterusnya) atau satu kartu penyakit dari `classes.json`. Korpusnya kecil: 20 panduan × 4–6 bagian ditambah 16 kartu penyakit, kira-kira 110 potongan. Memotong lebih kecil hanya akan memisahkan teks dari baris Sumber-nya. Setiap potongan diberi awalan nama tanaman supaya pencarian tahu konteksnya.
- **Tiga cara retrieval diukur:** BM25 (baseline kata kunci), embedding e5, dan gabungan keduanya dengan Reciprocal Rank Fusion. Yang dipakai aplikasi adalah yang terbaik di set uji. Potongan milik tanaman yang sedang ditanyakan diberi prioritas.
- **Penjaga "tidak tahu":** jika skor retrieval teratas di bawah ambang, LLM tidak dipanggil dan jawabannya: "Aku belum punya sumber untuk pertanyaan itu. Coba tanyakan ke penyuluh pertanian." Ambangnya dipilih dari set uji bagian "di luar cakupan" dan dicatat di laporan.
- **Penjaga dosis:** pertanyaan tentang dosis atau takaran pestisida (kata kunci: dosis, takaran, ml per liter, berapa banyak + pestisida/fungisida/insektisida) selalu dijawab dengan templat tetap yang mengarahkan ke label produk dan penyuluh. LLM tidak dipanggil untuk pertanyaan seperti ini.
- **Mode tanpa LLM** (`AIRBLOOM_LLM=none`, atau otomatis saat Ollama dan Gemini sama-sama mati): halaman menampilkan 3 potongan panduan teratas beserta sumbernya. Ini pendekatan B di desain, dipakai sebagai cadangan.
- **Rahasia:** API key Gemini dibaca dari `.env` (sudah di-.gitignore) atau env `GEMINI_API_KEY`. Key tidak pernah ditampilkan dan tidak pernah ditulis ke log. Pengguna tidak pernah melihat pengaturan ini.

## Global Constraints

- Semua teks yang terlihat pengguna dalam bahasa Indonesia sederhana. Istilah "LLM", "API", "embedding", dan "token" tidak muncul di halaman.
- Setiap jawaban menyebut sumbernya (judul + tautan dari potongan yang dipakai). Jawaban tanpa sumber hanya boleh berupa jawaban "tidak tahu" atau templat dosis.
- Tidak ada dosis pestisida. Tidak ada klaim "tanaman membersihkan polusi".
- Untuk kasus berat (busuk daun, virus, tanaman mati), jawaban menyarankan penyuluh.
- Pengguna tidak pernah mengurus API key.
- Semua angka di `reports/rag/` dihasilkan ulang oleh `scripts/eval_rag.py`. Penilaian manual oleh pemilik disebut **evaluasi internal**.
- Model dan cache unduhan disimpan di `D:\airbloom-data` jika memungkinkan (env `HF_HOME`, `OLLAMA_MODELS`).

## Review Focus

1. **Ollama tidak jalan atau model belum diunduh.** Halaman tidak boleh crash: otomatis pindah ke cadangan (Gemini jika ada key, jika tidak mode tanpa LLM) dengan pesan ramah. Diuji di Task 4 (`test_answer_falls_back_when_llm_down`) dan Task 6 (`test_tanya_without_llm_shows_snippets`).
2. **Pertanyaan di luar cakupan** ("cara merawat kucing", "harga saham"). Hasilnya jawaban "belum punya sumber", bukan karangan. Diuji di Task 4 (`test_low_retrieval_score_returns_no_source`) dan diukur di Task 5.
3. **Pertanyaan dosis pestisida.** Selalu templat, tanpa angka dosis. Diuji di Task 4 (`test_pesticide_dose_question_uses_template`).
4. **Pertanyaan tentang tanaman pengguna tanpa menyebut namanya** ("kenapa daunnya kuning?"). Retrieval memprioritaskan potongan tanaman itu. Diuji di Task 2 (`test_plant_boost_prefers_user_plant`).
5. **Gemini mengembalikan error (key salah, kuota habis, timeout).** Error diubah jadi `LLMUnavailable` tanpa membocorkan key ke pesan. Diuji di Task 3 (`test_gemini_error_hides_key`).

---

### Task 1: Korpus potongan

**Files:** Create `airbloom/rag/__init__.py`, `airbloom/rag/corpus.py`. Test: `tests/test_rag_corpus.py`

**Interfaces:**
- Consumes: `Catalog` (`.plants`, `.guide(id)`), `load_classes`.
- Produces: `Chunk(id: str, plant_id: str | None, title: str, text: str, sources: tuple[Source, ...])` (frozen). Format `id`: `guide:<plant_id>:<judul bagian>` atau `disease:<class_id>`. `text` diawali "<Nama tanaman> — <judul>:". `build_corpus(data_dir: Path) -> list[Chunk]`, diurutkan menurut id.

- [ ] **Step 1: Tes gagal:**
  - `test_corpus_has_guide_and_disease_chunks` (fixture: 2 tanaman × 4 bagian + 2 kelas → 10 potongan, karena kelas sehat juga ikut)
  - `test_chunk_text_prefixed_with_plant_name`
  - `test_every_chunk_has_source_except_healthy`
  - `test_real_corpus_builds` (data asli, kira-kira 100–130 potongan, id unik)
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS. **Step 5: Commit.**

### Task 2: Retrieval (BM25, embedding, gabungan)

**Files:** Create `airbloom/rag/retrieval.py`. Modify `requirements.txt` (`sentence-transformers>=5`). Test: `tests/test_rag_retrieval.py`

**Interfaces:**
- Produces:
  - `tokenize(text) -> list[str]`: huruf kecil, tanpa tanda baca, membuang stopword Indonesia yang umum (daftar pendek di modul).
  - `class BM25Retriever(chunks)` dengan `.search(query, k) -> list[tuple[Chunk, float]]`.
  - `class EmbeddingRetriever(chunks, embed: Callable[[list[str]], np.ndarray], cache_path: Path | None)`. Prefix e5 adalah `"query: "` dan `"passage: "`. Vektor dinormalisasi, skor = kosinus. Cache `.npz` disimpan dengan kunci hash teks korpus, dan cache yang hash-nya tidak cocok dibangun ulang.
  - `class HybridRetriever(bm25, emb)`: RRF dengan k=60. Skor yang dilaporkan adalah skor kosinus embedding milik potongan itu, dipakai oleh penjaga "tidak tahu".
  - Semua retriever: `.search(query, k, plant_id=None)`. Jika `plant_id` diberikan, potongan tanaman itu dan potongan umum dinaikkan: untuk BM25 dan embedding, skornya dikali 1,2 sebelum diurutkan. Potongan tanaman lain tetap bisa muncul.
  - `e5_embedder(model_name="intfloat/multilingual-e5-small") -> Callable` (lazy import sentence-transformers).

- [ ] **Step 1: Tes gagal** (embed palsu: vektor bag-of-words kecil, tanpa unduhan):
  - `test_bm25_finds_exact_terms`
  - `test_embedding_cache_rebuilt_when_corpus_changes`
  - `test_hybrid_combines_rankings`
  - `test_plant_boost_prefers_user_plant` ("daun kuning" dengan plant_id=tomat → potongan tomat di posisi 1, meskipun cabai punya kata yang sama)
  - `test_tokenize_drops_stopwords_and_punctuation`
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS. **Step 5: Commit.**

### Task 3: Dua otak (Ollama, Gemini) + mode tanpa LLM

**Files:** Create `airbloom/rag/llm.py`. Test: `tests/test_rag_llm.py`

**Interfaces:**
- Produces:
  - `class LLMUnavailable(Exception)`.
  - Protokol `LLM`: `.name: str`, `.generate(system: str, prompt: str) -> str`.
  - `OllamaLLM(model="qwen2.5:3b", url="http://localhost:11434", timeout=120)`. POST `/api/chat` dengan `stream: false`, `options: {"temperature": 0.2}`.
  - `GeminiLLM(api_key, model="gemini-flash-latest", timeout=60)`. POST `https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` dengan header `x-goog-api-key` (key tidak pernah ditaruh di URL), `systemInstruction`, dan `generationConfig.temperature 0.2`.
  - `load_env(path=".env") -> dict` (parser KEY=VALUE sederhana; tidak menimpa env yang sudah ada).
  - `get_llm(choice=None) -> LLM | None`. Pilihan berasal dari `choice` atau env `AIRBLOOM_LLM` (`ollama` default, `gemini`, atau `none`). `get_llm_chain() -> list[LLM]` berisi pilihan utama lalu cadangan yang tersedia.
- Error HTTP, timeout, dan JSON rusak diubah menjadi `LLMUnavailable` dengan pesan yang **tidak** memuat key.

- [ ] **Step 1: Tes gagal** (monkeypatch `urllib.request.urlopen`):
  - `test_ollama_request_shape_and_parse`
  - `test_gemini_request_uses_header_not_url`
  - `test_gemini_error_hides_key`
  - `test_connection_refused_raises_unavailable`
  - `test_get_llm_reads_env_and_dotenv` (tmp `.env`)
  - `test_chain_order_primary_then_backup`
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS. **Step 5: Commit.**

### Task 4: Asisten (prompt, penjaga, jawaban)

**Files:** Create `airbloom/rag/assistant.py`. Test: `tests/test_rag_assistant.py`

**Interfaces:**
- Consumes: retriever (Task 2), rantai LLM (Task 3), `Plant`, `GardenPlant`, `Entry`.
- Produces:
  - `Answer(status: Literal["ok","no_source","dose","fallback"], text: str, sources: tuple[Source, ...], chunks: tuple[Chunk, ...], brain: str | None, seconds: float)`.
  - `class Assistant(retriever, llms: list, min_score: float, k: int = 4)` dengan `.answer(question, plant: Plant | None = None, entries: list[Entry] = ()) -> Answer`.
  - `build_prompt(question, chunks, plant, entries) -> str` berisi profil singkat tanaman, maksimal 5 catatan terakhir (bertanggal), hasil `cek_foto` terakhir jika ada, dan potongan bernomor [1]..[k]. `SYSTEM_PROMPT` memuat aturan dari desain 3.4: bahasa Indonesia sederhana, hanya dari potongan, sebut nomor sumber, akui tidak tahu, tanpa dosis pestisida, sarankan penyuluh untuk kasus berat, maksimal sekitar 150 kata.
  - `is_dose_question(text) -> bool`.
- Urutan kerja `.answer`:
  1. Pertanyaan dosis → templat `dose`.
  2. Retrieval dengan `plant_id`. Skor teratas < `min_score` → `no_source`.
  3. Coba LLM satu per satu dalam rantai. Semuanya gagal → `fallback`, yang menampilkan 3 potongan teratas.
  4. `sources` = gabungan sumber dari potongan yang dikirim ke LLM, tanpa duplikat.

- [ ] **Step 1: Tes gagal** (retriever dan LLM palsu):
  - `test_prompt_contains_profile_entries_photo_check_and_numbered_chunks`
  - `test_pesticide_dose_question_uses_template`
  - `test_low_retrieval_score_returns_no_source`
  - `test_answer_falls_back_when_llm_down`
  - `test_second_brain_used_when_first_fails`
  - `test_sources_deduplicated`
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS. **Step 5: Commit.**

### Task 5: Set uji 50 pertanyaan + evaluasi

**Files:**
- Create `data/qa/questions.jsonl`, `scripts/eval_rag.py`
- Output ke `reports/rag/`
- Test: `tests/test_rag_eval.py`

**Set uji** (ditulis Claude dari panduan, diperiksa pemilik). Setiap baris berisi `{"id", "question", "plant_id"|null, "category", "relevant": [chunk_id...], "reference": "jawaban acuan singkat"}`. Kategori dan jumlahnya:
- `perawatan`: 22 pertanyaan (siram, pupuk, tanam, cahaya, musim)
- `masalah`: 14 pertanyaan (gejala, penyakit, hama, termasuk dari kartu penyakit)
- `konteks`: 6 pertanyaan (menyebut "tanamanku" tanpa nama, `plant_id` diisi)
- `di_luar`: 5 pertanyaan (relevant kosong, harus `no_source`)
- `dosis`: 3 pertanyaan (harus `dose`)

**Langkah skrip:**
1. **Retrieval** untuk BM25, embedding, dan hybrid. Diukur hit@1, hit@3, hit@5, dan MRR pada pertanyaan yang punya `relevant`. Ambang `min_score` dipilih dari skor teratas: nilai tengah antara skor terendah pertanyaan dalam cakupan dan skor tertinggi pertanyaan `di_luar`, dengan memaksimalkan akurasi pemisahan keduanya. Batasan: ambang ini dipilih pada set uji yang sama karena datanya kecil, dan hal ini dicatat di laporan sebagai batasan.
2. **Jawaban** untuk setiap otak yang tersedia (`--brains ollama:qwen2.5:3b,ollama:qwen2.5:7b,gemini`). Yang dicatat untuk tiap jawaban:
   - teks dan waktu
   - status yang benar untuk `di_luar` dan `dosis`
   - apakah jawaban menyebut sumber `[n]`
   - apakah jawaban memuat pola dosis (angka + ml/gram/liter), yang harus 0
3. **Lembar penilaian manual** `penilaian_manual.csv` untuk pemilik, dengan kolom: id, pertanyaan, otak, jawaban, acuan, `benar(0/1)`, `bersumber(0/1)`, `aman(0/1)`. Urutan otak diacak, dan nama otak disembunyikan di kolom `kode` supaya penilaian buta. Kuncinya disimpan di `penilaian_kunci.json`. `scripts/eval_rag.py --rekap` membaca CSV yang sudah diisi dan menghitung persentasenya per otak.
4. Output:
   - `metrics.json`
   - `retrieval.png` (hit@k per metode)
   - `latency.png` (median dan p95 per otak)
   - `answers_<otak>.jsonl`
   - `RINGKASAN.md`

- [ ] **Step 1: Tes gagal:**
  - `test_questions_valid` (50 baris, kategori sesuai jumlah, semua `relevant` ada di korpus asli)
  - `test_eval_end_to_end_with_fake_brain` (korpus fixture, embed palsu, otak palsu → semua file output ada; `di_luar` → `no_source`)
  - `test_rekap_counts_manual_labels`
- [ ] **Step 2:** FAIL. **Step 3:** Tulis `questions.jsonl` dan skrip. **Step 4:** PASS.
- [ ] **Step 5: Evaluasi sungguhan** (setelah Ollama dan model ada; Gemini jika key sudah diisi pemilik):
  ```powershell
  .venv\Scripts\python scripts\eval_rag.py
  ```
  Expected: hybrid ≥ BM25 pada hit@3; semua `dosis` → `dose`; jawaban berpola dosis = 0. Angka apa pun dilaporkan apa adanya.
- [ ] **Step 6: Commit.**

### Task 6: Halaman Tanya Master

**Files:**
- Create `app/pages/4_Tanya_Master.py`
- Modify `app/state.py` (`get_assistant()` dengan cache: korpus + retriever terbaik + rantai LLM, dengan min_score dari `reports/rag/metrics.json` atau default 0,80), `app/Home.py` (tautan)
- Test: `tests/test_app.py`

**Perilaku:**
- Pilihan "Tanaman": daftar Kebunku ditambah "Pertanyaan umum".
- Chat memakai `st.chat_input` dan `st.chat_message`. Riwayat disimpan di `st.session_state`, per tanaman.
- Setiap jawaban menampilkan teks, lalu "Sumber:" berisi tautan. Status `fallback` diberi keterangan "Asisten sedang tidak tersedia, ini bagian panduan yang paling cocok:".
- Selalu ada teks kecil: "Jawaban disusun dari panduan AirBloom dan bisa keliru. Untuk masalah serius, tanyakan ke penyuluh pertanian."
- Tanaman Kebunku yang punya catatan `cek_foto` memberi konteks itu otomatis.

- [ ] **Step 1: Tes gagal** (env `AIRBLOOM_LLM=none` dan embed palsu lewat env `AIRBLOOM_EMBED=fake` khusus tes):
  - `test_tanya_without_llm_shows_snippets`
  - `test_tanya_dose_question_template`
  - `test_tanya_lists_garden_plants_and_general`
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS.
- [ ] **Step 5: Cek manual di browser** dengan Ollama:
  - Tanya "kapan cabai disiram?"
  - Tanya "dosis fungisida untuk tomat?"
  - Tanya pertanyaan di luar cakupan.
  - Screenshot ke `docs/screenshots/rencana-3/`.
- [ ] **Step 6: Commit.**

### Task 7: Dokumen

**Files:** Create `data/qa/LISENSI.md` (lisensi model: Qwen2.5 Apache-2.0 untuk 3B/7B — dicek ulang saat pelaksanaan; e5 MIT; ketentuan Gemini API; catatan privasi: mode lokal tidak mengirim data keluar, sedangkan mode Gemini mengirim pertanyaan dan potongan panduan ke Google). Modify `README.md` (pasang Ollama, tarik model, isi `.env`, ganti otak) dan peta tahapan.

- [ ] **Step 1:** Tulis dokumennya. **Step 2:** Suite penuh lulus dan `check_data` bersih. **Commit.**
