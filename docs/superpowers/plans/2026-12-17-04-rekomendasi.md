# Rencana 4 — Rekomendasi Tanaman (hybrid)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pengguna menceritakan kondisinya dengan bahasa bebas ("kos, balkon panas siang, sering pergi") atau mengisi formulir. AirBloom lalu menyarankan maksimal 5 tanaman beserta alasannya, dan setiap tanaman bisa langsung ditambahkan ke Kebunku. Kualitasnya diukur dengan 30 deskripsi uji, yaitu ketepatan per field dan Precision@5/NDCG@5 dibandingkan baseline.

**Architecture:** Paket baru `airbloom/rec/` terdiri dari tiga bagian:
- `criteria.py`: skema kriteria, pembaca kata kunci (baseline), dan pembaca LLM.
- `rank.py`: filter kelayakan, skor berbobot, baseline katalog, dan syarat yang membatasi.
- `explain.py`: alasan templat dan alasan tulisan LLM, dengan penjaga isi.

Otak LLM memakai `get_llm_chain()` yang sudah ada di `airbloom/rag/llm.py`. Kalau semua otak mati, aplikasi tetap jalan dengan pembaca kata kunci dan alasan templat. `scripts/eval_rec.py` menulis hasilnya ke `reports/rec/`.

**Tech Stack:** Tidak ada dependensi baru. Ollama `qwen2.5:3b` (default) dan `qwen2.5:7b` untuk pembanding, plus Gemini jika key sudah diisi. Grafik dibuat dengan matplotlib.

**Spec:** `docs/design/2026-12-15-airbloom-ai-design.md` (bagian 2 langkah 1, 3.2, 4, 6, 7)

## Keputusan pembuat (bagian 10 desain menyerahkan bobot pemeringkatan ke pembuat)

- **Skema kriteria (tetap):**

  | Field | Nilai yang boleh | Wajib? |
  |---|---|---|
  | `location` | kunci `LOCATIONS` | wajib |
  | `light` | kunci `LIGHTS` | wajib |
  | `time` | `sedikit` / `sedang` / `banyak` (waktu luang untuk merawat) | tidak |
  | `goal` | `pangan` / `hias` / `keduanya` | tidak |
  | `hot` | true / false (tempatnya panas) | tidak |
  | `quick_harvest` | true / false (ingin cepat panen) | tidak |

  Field yang tidak disebut ditulis `null`, tidak ditebak. Kalau `location` atau `light` masih kosong, halaman **bertanya balik** dan tidak menebak. Field yang tidak wajib dan kosong artinya "tidak masalah".
- **Filter kelayakan (dibuang):**
  - tempat tidak cocok;
  - cahaya tidak cocok (cahaya di tempat pengguna harus ada di `lights` tanaman);
  - tujuan tidak cocok (`pangan` membuang kelompok `hias`, `hias` hanya menyisakan `hias`).

  Desain menaruh tujuan di skor. Di rencana ini tujuan dipindah ke filter, karena tanaman hias yang disarankan ke orang yang ingin panen sayur bukan saran yang cocok.
- **Skor (0–1, bobot dicatat di laporan):**

  | Komponen | Bobot | Nilai |
  |---|---|---|
  | Kesulitan vs waktu luang | 0,5 | batas kesulitan: `sedikit`→1, `sedang`→2, `banyak`→3; jika kosong dianggap 2 karena target pengguna orang awam. Kesulitan ≤ batas → 1; satu tingkat di atas batas → 0,5; lebih tinggi atau tidak diketahui → 0 |
  | Panas | 0,3 | hanya jika `hot=true`. `heat_tolerance` high → 1, medium → 0,5, low/unknown → 0 |
  | Cepat panen | 0,2 | hanya jika `quick_harvest=true`. `days_to_harvest` ≤ 45 → 1, ≤ 75 → 0,5, lebih lama atau null → 0 |

  Urutan: skor menurun, lalu nama lokal. **Atribut yang tidak diketahui tidak pernah mendapat poin dan tidak pernah disebut sebagai alasan.**
- **Baseline:** filter yang sama, lalu urut abjad. Ini sama dengan yang sudah diberikan halaman Katalog. Pemeringkatan dianggap berguna kalau mengalahkan baseline ini.
- **Label relevansi ditulis sebelum kode pemeringkatan** (Task 1 di-commit lebih dulu dari Task 3). Tujuannya supaya label tidak disalin dari rumus skor. Label dibuat dari panduan dan sumber tanaman: 2 = sangat cocok, 1 = cocok, tidak disebut = 0. Claude menulis draf, lalu pemilik memeriksa. Risiko label melingkar tetap dicatat di bagian Limitations.
- **Alasan LLM:** satu panggilan untuk kelima tanaman, dengan keluaran JSON `{id: kalimat}`. Setiap kalimat dibuang dan diganti templat jika:
  - memuat angka yang tidak ada di fakta tanaman itu;
  - kena pola polusi `_POLLUTION`;
  - lebih dari 300 karakter;
  - kosong.

## Global Constraints

- Semua teks yang terlihat pengguna dalam bahasa Indonesia sederhana. Istilah "LLM", "API", "JSON", dan "skor" tidak muncul di halaman.
- Alasan hanya boleh memakai atribut tanaman yang cocok dan diketahui. Tidak ada klaim "tanaman membersihkan polusi". Tidak ada dosis.
- Pengguna tidak pernah mengurus API key. Otak dipilih lewat `AIRBLOOM_LLM` / `AIRBLOOM_LLM_BACKUP`, sama seperti Tanya Master.
- Semua angka di `reports/rec/` dihasilkan ulang oleh `scripts/eval_rec.py`. Label dan penilaian disebut **evaluasi internal**.
- `data/user/` tidak pernah di-commit. Teks cerita pengguna tidak disimpan ke disk.

## Review Focus

1. **Otak mengembalikan JSON rusak atau nilai di luar skema** (misalnya `"location": "balkon"` atau teks biasa). Nilai yang tidak sah menjadi `null` dan dicatat di `invalid`. Kalau JSON-nya rusak, sistem mencoba otak berikutnya lalu pembaca kata kunci, tanpa crash. Diuji di Task 2 (`test_llm_invalid_values_become_null`, `test_broken_json_falls_back_to_keywords`).
2. **Cerita tanpa tempat atau cahaya** ("pengen nanam sayur"). Halaman bertanya balik dan tidak menampilkan saran tebakan. Diuji di Task 2 (`test_missing_required`) dan Task 6 (`test_saran_asks_back_when_light_unknown`).
3. **Kombinasi yang hampir tidak punya tanaman** (dalam ruangan + matahari langsung). Halaman menampilkan 0–4 tanaman dan menyebut syarat yang membatasi. Diuji di Task 3 (`test_limiting_names_binding_filter`) dan Task 6 (`test_saran_shows_limiting_when_empty`).
4. **Atribut `unknown`/`null`** (misalnya `heat_tolerance` tomat). Tidak mendapat poin dan tidak muncul sebagai alasan. Diuji di Task 3 (`test_unknown_attribute_earns_nothing`) dan Task 4 (`test_template_never_mentions_unknown`).
5. **LLM mengarang fakta di alasan** (angka panen palsu, klaim polusi). Kalimat itu diganti templat. Diuji di Task 4 (`test_invented_number_replaced_by_template`, `test_pollution_claim_replaced`).

---

### Task 1: Data uji (30 deskripsi + label relevansi)

**Files:** Create `data/rec/descriptions.jsonl`. Test: `tests/test_rec_data.py`

**Interfaces:**
- Produces: setiap baris `{"id": "d01", "text": str, "expected": {location, light, time, goal, hot, quick_harvest} (nilai atau null), "relevant": {plant_id: 1|2}}`.

- [ ] **Step 1:** Tulis tes gagal `test_descriptions_valid`. Tes ini memeriksa:
  - 30 baris dengan id unik;
  - semua kunci `expected` ada dan nilainya sah menurut skema;
  - setiap id di `relevant` ada di katalog dan bernilai 1 atau 2;
  - minimal 5 baris dengan `location` atau `light` null (kasus tanya balik), dan baris seperti itu tidak punya `relevant`;
  - minimal 24 baris bisa diperingkat (ada `location`, `light`, dan minimal satu tanaman relevan);
  - minimal 3 baris untuk masing-masing tempat;
  - minimal 5 baris dengan `goal=hias`.
- [ ] **Step 2:** Jalankan `.venv/Scripts/python -m pytest tests/test_rec_data.py -q`. Expected: FAIL (file belum ada).
- [ ] **Step 3:** Tulis 30 deskripsi dengan gaya bahasa sehari-hari yang beragam (kos, rumah tapak, kantor, singkatan, typo ringan). `expected` hanya diisi untuk hal yang benar-benar dikatakan. `relevant` dilabeli dari panduan dan atribut bersumber, **tanpa melihat rumus skor**.
- [ ] **Step 4:** Jalankan tes yang sama. Expected: PASS.
- [ ] **Step 5:** Commit `data/rec/descriptions.jsonl tests/test_rec_data.py` dengan pesan "Data uji rekomendasi: 30 deskripsi dan label relevansi".

### Task 2: Kriteria (skema, pembaca kata kunci, pembaca LLM)

**Files:** Create `airbloom/rec/__init__.py`, `airbloom/rec/criteria.py`. Test: `tests/test_rec_criteria.py`

**Interfaces:**
- Consumes: `LOCATIONS`, `LIGHTS` (`airbloom.kb`); `LLMUnavailable` dan objek otak dengan `.name` dan `.generate(system, prompt) -> str`.
- Produces:
  - `TIMES = ("sedikit", "sedang", "banyak")`, `GOALS = ("pangan", "hias", "keduanya")`, `FIELDS = ("location", "light", "time", "goal", "hot", "quick_harvest")`, `REQUIRED = ("location", "light")`.
  - `Criteria` (frozen dataclass, semua field default `None`).
  - `validate_criteria(raw: dict) -> tuple[Criteria, tuple[str, ...]]`, yang mengembalikan kriteria sah dan nama field yang tidak sah.
  - `missing_required(c: Criteria) -> list[str]`.
  - `keyword_criteria(text: str) -> Criteria`.
  - `Extraction(criteria, brain: str, seconds: float, invalid: tuple[str, ...])`.
  - `extract_criteria(text: str, llms: list) -> Extraction`. Semua otak dicoba berurutan, lalu pembaca kata kunci dengan `brain="kata-kunci"`.

- [ ] **Step 1:** Tulis tes gagal:
  - `test_validate_keeps_valid_and_nulls_invalid` (`{"location": "balkon", "light": "tinggi", "hot": "ya"}` → light tetap `tinggi`, invalid `("location", "hot")`)
  - `test_missing_required`
  - `test_keywords_balcony_hot_busy` ("kos, balkon panas siang, sering pergi" → `pot_balkon`, `tinggi`, `time=sedikit`, `hot=True`)
  - `test_keywords_shade_indoor` ("meja kantor, jarang kena matahari" → `dalam_ruang`, `rendah`). Frasa "jarang/tidak kena matahari" dicek sebelum "kena matahari".
  - `test_keywords_leave_unsaid_null` ("pengen nanam sayur" → `goal=pangan`, `location`/`light` None)
  - `test_llm_extraction_used` (otak palsu mengembalikan JSON yang dibungkus teks → kriteria terbaca, `brain` = nama otak)
  - `test_llm_invalid_values_become_null`
  - `test_broken_json_falls_back_to_keywords` (otak pertama mengembalikan teks biasa, otak kedua melempar `LLMUnavailable` → `brain="kata-kunci"`)
  - `test_no_llms_uses_keywords`
- [ ] **Step 2:** Jalankan `.venv/Scripts/python -m pytest tests/test_rec_criteria.py -q`. Expected: FAIL (modul belum ada).
- [ ] **Step 3:** Implementasi.
  - System prompt pembaca LLM: menjelaskan skema dan nilai yang boleh, meminta `null` untuk hal yang tidak disebut, "jangan menebak", dan hanya membalas JSON.
  - JSON diambil dengan regex `\{.*\}` (DOTALL) lalu `json.loads`.
  - JSON gagal dibaca atau bukan objek → otak berikutnya.
- [ ] **Step 4:** Jalankan tes yang sama. Expected: PASS.
- [ ] **Step 5:** Commit dengan pesan "Kriteria rekomendasi: skema, pembaca kata kunci, pembaca LLM".

### Task 3: Filter, skor, baseline, dan metrik peringkat

**Files:** Create `airbloom/rec/rank.py`. Modify `airbloom/metrics.py`. Test: `tests/test_rec_rank.py`, tambah ke `tests/test_metrics.py`

**Interfaces:**
- Consumes: `Plant`, `GROUPS`, `LOCATIONS`, `LIGHTS`, `Criteria`.
- Produces:
  - `WEIGHTS = {"difficulty": 0.5, "heat": 0.3, "harvest": 0.2}`.
  - `feasible(p: Plant, c: Criteria) -> bool`.
  - `Scored(plant: Plant, score: float, reasons: tuple[str, ...])`. `reasons` berisi frasa fakta yang cocok, misalnya "cocok untuk pot di balkon/teras", "cocok dengan cahaya matahari langsung", "mudah dirawat", "tahan panas", "bisa dipanen sekitar 20 hari".
  - `Recommendation(items: tuple[Scored, ...], limiting: tuple[str, ...])`.
  - `recommend(plants, c: Criteria, k: int = 5) -> Recommendation`.
  - `baseline(plants, c: Criteria, k: int = 5) -> list[Plant]`.
  - Di `airbloom/metrics.py`: `precision_at_k(ranked_ids, relevant: dict, k) -> float` dan `ndcg_at_k(ranked_ids, relevant: dict, k) -> float`. NDCG memakai gain = label dan diskon log2. Ideal-nya diambil dari label yang diurutkan. Tanpa label relevan → 0.
  - `limiting` hanya diisi bila `len(items) < k`. Isinya nama syarat (misalnya "tempat: Dalam ruangan dekat jendela"). Satu syarat masuk daftar kalau ada tanaman yang lolos dua syarat lain tetapi gagal di syarat itu.

- [ ] **Step 1:** Tulis tes gagal memakai tanaman buatan (`parse_plant` dari dict):
  - `test_filter_location_light_goal`
  - `test_easy_beats_hard_when_busy`
  - `test_heat_only_counts_when_hot`
  - `test_quick_harvest_prefers_short_days`
  - `test_unknown_attribute_earns_nothing` (`heat_tolerance="unknown"` dengan `hot=True` → skor panas 0, "tahan panas" tidak ada di reasons)
  - `test_ties_sorted_by_name`
  - `test_limiting_names_binding_filter` (dalam_ruang + tinggi → items kosong, limiting menyebut cahaya)
  - `test_baseline_is_filtered_alphabetical`
  - `test_real_catalog_indoor_shade` (katalog asli, dalam_ruang + rendah → lidah mertua, sirih gading, lili paris)
  - `test_precision_and_ndcg_known_values`. Contoh: peringkat `[a, b, c]`, label `{a: 2, c: 1}`, k=3 → P = 2/3, NDCG = (2 + 1/2) / (2 + 1/log2(3)).
- [ ] **Step 2:** Jalankan `.venv/Scripts/python -m pytest tests/test_rec_rank.py tests/test_metrics.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implementasi sesuai tabel di "Keputusan pembuat".
- [ ] **Step 4:** Jalankan tes yang sama. Expected: PASS.
- [ ] **Step 5:** Commit dengan pesan "Pemeringkatan rekomendasi: filter, skor berbobot, baseline, P@k/NDCG".

### Task 4: Alasan (templat + LLM dengan penjaga)

**Files:** Create `airbloom/rec/explain.py`. Test: `tests/test_rec_explain.py`

**Interfaces:**
- Consumes: `Scored`, `_POLLUTION` (dari `airbloom.rag.assistant`; diganti nama menjadi `POLLUTION` publik, dan pemakaian di assistant ikut disesuaikan).
- Produces:
  - `template_reason(s: Scored) -> str`, misalnya "Lidah mertua cocok untuk dalam ruangan dekat jendela, cocok dengan cahaya teduh, dan mudah dirawat."
  - `explain(items: tuple[Scored, ...], llms: list) -> tuple[dict[str, str], str | None]`. Kembaliannya alasan per id tanaman dan nama otak yang dipakai, atau `None` jika semua alasan dari templat. Setiap kalimat LLM yang gagal penjaga diganti templat untuk tanaman itu saja.

- [ ] **Step 1:** Tulis tes gagal:
  - `test_template_uses_only_reasons`
  - `test_template_never_mentions_unknown`
  - `test_llm_reasons_used_when_clean`
  - `test_invented_number_replaced_by_template` (LLM menulis "panen 10 hari" padahal fakta 20 → templat)
  - `test_pollution_claim_replaced`
  - `test_missing_id_and_bad_json_use_template`
  - `test_no_llm_all_template` (otak `None`)
- [ ] **Step 2:** Jalankan `.venv/Scripts/python -m pytest tests/test_rec_explain.py tests/test_rag_assistant.py -q`. Expected: FAIL di tes baru.
- [ ] **Step 3:** Implementasi. Prompt berisi daftar `id: nama — fakta1; fakta2`. Instruksinya: "tulis satu kalimat ramah per tanaman, hanya dari fakta ini".
- [ ] **Step 4:** Jalankan tes yang sama. Expected: PASS, termasuk semua tes assistant lama.
- [ ] **Step 5:** Commit dengan pesan "Alasan rekomendasi: templat dan LLM dengan penjaga fakta".

### Task 5: Skrip evaluasi

**Files:** Create `scripts/eval_rec.py`. Test: `tests/test_rec_eval.py`

**Interfaces:**
- Consumes:
  - semua fungsi Task 2–4;
  - `make_brain` dan `SERIES` dari `scripts/eval_rag.py` (diimpor, tidak disalin);
  - `Catalog.load`.
- Produces:
  - `extraction_metrics(rows) -> dict`, berisi akurasi per field, akurasi rata-rata, `guessed` (jumlah field yang seharusnya null tapi diisi), dan latensi median/p95;
  - `ranking_metrics(catalog, descriptions, k=5) -> dict`, berisi P@5 dan NDCG@5 untuk `hybrid` dan `baseline` di kriteria acuan (`expected`), dihitung atas baris yang bisa diperingkat;
  - `run(data_dir, desc_path, out, brains) -> dict`. Fungsi ini juga mengukur ujung-ke-ujung (kriteria hasil otak → peringkat) per otak dan `explain_guarded` (jumlah kalimat yang diganti templat). Hasilnya ditulis ke `reports/rec/metrics.json`, `RINGKASAN.md`, `extraction.png` (batang per field per otak), `ranking.png` (P@5/NDCG hybrid vs baseline), dan `answers_<otak>.jsonl`.
  - `main` dengan `--brains` (default `ollama:qwen2.5:3b,ollama:qwen2.5:7b,gemini`; `kata-kunci` selalu ikut sebagai baseline). Setiap otak dipanaskan dengan satu panggilan sebelum diukur.

- [ ] **Step 1:** Tulis tes gagal:
  - `test_extraction_metrics_counts_guesses`
  - `test_ranking_metrics_real_data_runs` (nilai 0–1, kunci `hybrid`/`baseline`)
  - `test_run_end_to_end_with_fake_brain` (otak palsu yang selalu mengembalikan `expected` → akurasi 1,0; semua file keluaran ada)
- [ ] **Step 2:** Jalankan `.venv/Scripts/python -m pytest tests/test_rec_eval.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implementasi. Gaya grafik sama dengan `eval_rag.py`: palet `SERIES`, legenda di bawah.
- [ ] **Step 4:** Jalankan tes yang sama. Expected: PASS.
- [ ] **Step 5:** Commit dengan pesan "eval_rec: ketepatan kriteria, P@5/NDCG vs baseline, grafik".

### Task 6: Halaman Saran Tanaman

**Files:** Create `app/pages/0_Saran_Tanaman.py`. Modify `app/Home.py` (tautan pertama "Cari tanaman cocok"). Test: tambah ke `tests/test_app.py`

**Interfaces:**
- Consumes: `get_catalog`, `get_store`, `get_llm_chain`, `extract_criteria`, `missing_required`, `recommend`, `explain`.
- Produces: halaman dengan tata letak berikut.
  1. Kotak cerita dan tombol "Isi dari cerita". Kriteria hasil pembacaan disimpan di `session_state`.
  2. Formulir berisi enam field yang sudah terisi dari cerita. Untuk tempat dan cahaya, nilai kosong ditampilkan sebagai "Pilih dulu" (`index=None`). Field lain punya pilihan "Tidak masalah".
  3. Tombol "Cari tanaman".
     - Jika tempat atau cahaya kosong, muncul peringatan yang bertanya balik dan tidak ada saran.
     - Jika lengkap, muncul sampai 5 kartu: nama, alasan, dan tombol "Tambah ke Kebunku" (`store.add_plant`). Jika hasilnya kurang dari 5, muncul keterangan "Hanya N tanaman cocok. Yang membatasi: …".

  Teks cerita tidak ditulis ke disk.

- [ ] **Step 1:** Tulis tes gagal. Fixture memakai `AIRBLOOM_LLM=none`, jadi pembaca yang dipakai adalah pembaca kata kunci dan alasannya dari templat.
  - `test_saran_from_story_shows_plants` ("kamar kos, meja dekat jendela, jarang kena matahari" → muncul lidah mertua)
  - `test_saran_asks_back_when_light_unknown`
  - `test_saran_shows_limiting_when_empty` (dalam ruangan + matahari langsung)
  - `test_saran_add_to_kebunku`
  - `test_home_links_saran`
- [ ] **Step 2:** Jalankan `.venv/Scripts/python -m pytest tests/test_app.py -q`. Expected: FAIL di tes baru.
- [ ] **Step 3:** Implementasi halaman.
- [ ] **Step 4:** Jalankan semua tes, `.venv/Scripts/python -m pytest -q`. Expected: semua PASS.
- [ ] **Step 5:** Commit dengan pesan "Halaman Saran Tanaman".

### Task 7: Evaluasi sungguhan, dokumen, dan cek di browser

**Files:** `reports/rec/*` (dihasilkan). Modify `README.md` (bagian "Saran tanaman" dan baris peta), `docs/superpowers/plans/2026-12-16-00-peta-tahapan.md` (baris 4), `data/qa/LISENSI.md` (privasi: cerita pengguna diproses otak yang sama).

- [ ] **Step 1:** Pastikan Ollama jalan. Lalu jalankan `.venv/Scripts/python scripts/eval_rec.py`. Expected: `reports/rec/metrics.json` berisi `kata-kunci` dan minimal satu otak Ollama. Gemini dilewati jika key kosong.
- [ ] **Step 2:** Lihat kedua grafik. Label tidak boleh tumpang tindih dan angkanya harus sama dengan `metrics.json`.
- [ ] **Step 3:** Perbarui README, peta tahapan, dan LISENSI. Angka hasil evaluasi dikutip dari `RINGKASAN.md`.
- [ ] **Step 4:** Buka halaman di browser dan coba satu cerita lengkap, satu cerita tanpa cahaya, dan satu kombinasi kosong. Simpan screenshot ke `docs/screenshots/rencana-4/`.
- [ ] **Step 5:** Jalankan `.venv/Scripts/python -m pytest -q`. Expected: semua PASS. Lalu commit `reports/rec docs README.md data/qa/LISENSI.md` dengan pesan "Hasil evaluasi rekomendasi dan dokumen".
