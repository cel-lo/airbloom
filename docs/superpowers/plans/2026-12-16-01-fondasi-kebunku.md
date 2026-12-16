# Rencana 1 — Fondasi: Basis Pengetahuan + Kebunku

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Membuat basis pengetahuan tanaman yang tervalidasi (20 tanaman pertama beserta panduan bersumber) dan aplikasi Streamlit tempat pengguna menjelajah katalog, menambah tanaman ke Kebunku, mencatat progres dengan foto, dan melihat pengingat siram.

**Architecture:** Paket Python `airbloom/` berisi logika murni yang bisa diuji: data tanaman, panduan, penyimpanan Kebunku di SQLite, dan pengingat. `app/` berisi halaman Streamlit tipis yang hanya memanggil paket itu. Data tanaman berupa `data/plants.json` dan panduan `data/guides/<plant_id>.md`. Data pengguna disimpan di `data/user/`, yang tidak ikut masuk git.

**Tech Stack:** Python 3.14 (jika paket gagal terpasang, gunakan 3.12), Streamlit, Pillow, pytest, SQLite bawaan Python.

**Spec:** `docs/design/2026-12-15-airbloom-ai-design.md` (bagian 2, 3.1, 5, 5a, 6)

## Global Constraints

- Semua teks yang terlihat pengguna dalam bahasa Indonesia sederhana. Pengguna tidak pernah melihat istilah teknis seperti API, model, atau JSON.
- Atribut tanpa sumber tidak masuk. Nilai yang tidak diketahui ditulis `"unknown"`, tidak ditebak.
- Tidak ada klaim "tanaman membersihkan polusi" di mana pun.
- Bukan tujuan: tampilan cantik, akun/login, aplikasi HP, deployment publik. Tampilan cukup fungsional.
- Aplikasi demo dijalankan dengan satu perintah: `streamlit run app/Home.py`.
- Data pengguna (`data/user/`) tidak boleh masuk git.

## Review Focus

1. **File yang di-upload bukan gambar, rusak, atau sangat besar.** Harus ditolak dengan pesan jelas dan tidak menyimpan entri setengah jadi. Diuji di Task 3 (`test_add_entry_rejects_non_image`, `test_add_entry_rejects_oversized_photo`).
2. **Menghapus tanaman yang sudah punya banyak catatan.** Catatan dan fotonya ikut terhapus, tanpa sisa yatim. Aplikasi meminta konfirmasi dulu. Diuji di Task 3 (`test_remove_plant_deletes_entries_and_photos`).
3. **Tanggal di masa depan atau sebelum tanggal mulai tanam.** Ditolak. Diuji di Task 3 (`test_add_entry_rejects_future_date`, `test_add_entry_rejects_before_start`).
4. **Pencarian dengan nama lain** ("cabe" untuk cabai, "selada air" vs "selada"; huruf besar/kecil). Tetap ketemu lewat `aliases`. Diuji di Task 2 (`test_search_matches_alias_case_insensitive`).
5. **Tanaman di katalog yang panduannya belum ada atau salah format.** Validator harus gagal sebelum aplikasi jalan, bukan aplikasi yang crash. Diuji di Task 2 (`test_check_data_reports_missing_guide`).

---

### Task 1: Kerangka proyek dan skema data tanaman

**Files:**
- Create: `FINAL AIRBLOOM/README.md`, `.gitignore`, `requirements.txt`, `pyproject.toml` (konfigurasi pytest: `pythonpath = ["."]`)
- Create: `airbloom/__init__.py`, `airbloom/kb.py`
- Test: `tests/test_kb.py`

**Interfaces:**
- Produces:
  - Konstanta di `airbloom/kb.py`:
    - `GROUPS = {"sayur_daun": "Sayur daun", "sayur_buah": "Sayur buah", "umbi": "Umbi", "herba": "Herba & bumbu", "buah": "Buah", "hias": "Tanaman hias"}`
    - `LOCATIONS = {"pot_balkon": "Pot di balkon/teras", "pekarangan": "Pekarangan", "dalam_ruang": "Dalam ruangan dekat jendela"}`
    - `LIGHTS = {"rendah": "Teduh", "sedang": "Terang tidak langsung", "tinggi": "Matahari langsung"}`
    - `LEVELS = ("low", "medium", "high", "unknown")`
  - `@dataclass(frozen=True) class Source: title: str; url: str`
  - `@dataclass(frozen=True) class Plant` dengan field: `id: str`, `local_name: str`, `scientific_name: str`, `aliases: tuple[str, ...]`, `group: str`, `locations: tuple[str, ...]`, `lights: tuple[str, ...]`, `water_interval_days: int | None`, `difficulty: int` (1–3), `days_to_harvest: int | None`, `mature_size_cm: int | None`, `heat_tolerance: str` (LEVELS), `season_notes: dict[str, str]` (kunci `hujan`, `kemarau`), `common_problems: tuple[str, ...]`, `supported_by_disease_model: bool`, `sources: tuple[Source, ...]`
  - `validate_plant(raw: dict) -> list[str]`: daftar pesan error berbahasa Indonesia; list kosong berarti valid.
  - `parse_plant(raw: dict) -> Plant`: memanggil `validate_plant`; melempar `ValueError` berisi semua pesan jika tidak valid.

- [ ] **Step 1:** `git init` di `FINAL AIRBLOOM/`. Buat `.gitignore` (`.venv/`, `__pycache__/`, `data/user/`, `.env`, `*.db`). Buat venv dan pasang `requirements.txt` (`streamlit`, `pillow`, `pytest`). Verifikasi: `python -c "import streamlit, PIL, pytest"` tanpa error. Jika gagal karena Python 3.14, buat venv dengan Python 3.12 dan catat di README.
- [ ] **Step 2: Tulis tes yang gagal** di `tests/test_kb.py`. Gunakan fixture `valid_raw()` (satu tanaman lengkap: cabai rawit, `id="cabai-rawit"`).
  - `test_valid_plant_has_no_errors`: `validate_plant(valid_raw()) == []`
  - `test_missing_sources_is_error`: `sources=[]` → ada error yang menyebut `"sumber"`
  - `test_unknown_group_location_light_rejected`: `group="pohon"`, `locations=["atap"]`, `lights=["redup"]` → tepat 3 error
  - `test_difficulty_out_of_range`: `difficulty=4` → error
  - `test_id_must_be_slug`: `id="Cabai Rawit"` → error (pola `^[a-z0-9]+(-[a-z0-9]+)*$`)
  - `test_heat_tolerance_accepts_unknown`: `heat_tolerance="unknown"` → valid
  - `test_season_notes_keys`: kunci selain `hujan`/`kemarau` → error
  - `test_parse_plant_raises_with_all_messages`: raw dengan 2 kesalahan → `ValueError` yang pesannya memuat keduanya
- [ ] **Step 3:** Jalankan `pytest tests/test_kb.py -v`. Harapan: FAIL (modul belum ada).
- [ ] **Step 4:** Implementasikan `airbloom/kb.py` sesuai Interfaces. `None` untuk `water_interval_days`/`days_to_harvest` berarti tidak diketahui atau tidak berlaku.
- [ ] **Step 5:** Jalankan `pytest tests/test_kb.py -v`. Harapan: semua PASS.
- [ ] **Step 6:** Commit: `git add -A && git commit -m "Kerangka proyek dan skema data tanaman"`

### Task 2: Pemuat katalog, panduan, pencarian, dan pemeriksa data

**Files:**
- Create: `airbloom/catalog.py`, `scripts/check_data.py`
- Create (fixture uji): `tests/fixtures/plants.json` (2 tanaman), `tests/fixtures/guides/*.md`
- Test: `tests/test_catalog.py`

**Interfaces:**
- Consumes: `Plant`, `parse_plant` (Task 1)
- Produces:
  - Format panduan `data/guides/<plant_id>.md`: judul `# <Nama>`, lalu bagian `## <Judul bagian>`. Setiap bagian diakhiri satu baris `Sumber: [judul](url); [judul](url)`. Bagian wajib: `Menanam`, `Menyiram`, `Memupuk`, `Masalah umum`.
  - `@dataclass(frozen=True) class GuideSection: title: str; text: str; sources: tuple[Source, ...]`
  - `@dataclass(frozen=True) class Guide: plant_id: str; sections: tuple[GuideSection, ...]`
  - `class Catalog` dengan `Catalog.load(data_dir: Path) -> Catalog`, `.plants: tuple[Plant, ...]` (urut `local_name`), `.get(plant_id: str) -> Plant | None`, `.guide(plant_id: str) -> Guide`, `.search(text: str = "", group: str | None = None, location: str | None = None, light: str | None = None) -> list[Plant]`
  - `check_data(data_dir: Path) -> list[str]`: semua masalah data (tanaman tidak valid, id ganda, panduan hilang, bagian wajib hilang, bagian tanpa baris Sumber). `scripts/check_data.py` mencetaknya dan keluar dengan kode 1 jika ada masalah.

- [ ] **Step 1: Tulis tes yang gagal** di `tests/test_catalog.py`:
  - `test_load_sorts_by_local_name`
  - `test_search_matches_alias_case_insensitive`: `search("CABE")` menemukan tanaman dengan alias `"cabe rawit"`
  - `test_search_combines_filters`: `group` + `location` + `light` bersifat AND
  - `test_guide_parses_sections_and_sources`: 4 bagian, setiap `sources` tidak kosong
  - `test_check_data_reports_missing_guide`: tanaman tanpa file panduan → 1 masalah yang menyebut id-nya
  - `test_check_data_reports_section_without_source`
  - `test_check_data_reports_duplicate_id`
  - `test_check_data_clean_fixture`: fixture valid → `[]`
- [ ] **Step 2:** Jalankan `pytest tests/test_catalog.py -v`. Harapan: FAIL.
- [ ] **Step 3:** Implementasikan `airbloom/catalog.py` dan `scripts/check_data.py`. Pencarian memakai `casefold()` terhadap `local_name`, `scientific_name`, dan `aliases`.
- [ ] **Step 4:** Jalankan `pytest -v`. Harapan: semua PASS.
- [ ] **Step 5:** Commit: `"Pemuat katalog, panduan, dan pemeriksa data"`

### Task 3: Penyimpanan Kebunku (SQLite) dan foto

**Files:**
- Create: `airbloom/garden.py`
- Test: `tests/test_garden.py` (memakai `tmp_path`)

**Interfaces:**
- Produces:
  - `ENTRY_KINDS = {"catatan": "Catatan", "siram": "Siram", "pupuk": "Pupuk", "pangkas": "Pangkas", "pindah_pot": "Pindah pot", "panen": "Panen", "foto": "Foto progres"}`. Rencana 2 akan menambahkan `"cek_foto"`.
  - `MAX_PHOTO_BYTES = 10 * 1024 * 1024`
  - `@dataclass(frozen=True) class GardenPlant: id: int; plant_id: str; nickname: str; started_on: date`
  - `@dataclass(frozen=True) class Entry: id: int; garden_plant_id: int; kind: str; on: date; note: str; photo_path: str | None`
  - `class GardenStore(root: Path)`: membuat `root/garden.db` dan `root/photos/`. Metode:
    - `add_plant(plant_id: str, nickname: str, started_on: date) -> int`
    - `list_plants() -> list[GardenPlant]`
    - `get_plant(gp_id: int) -> GardenPlant | None`
    - `remove_plant(gp_id: int) -> None`
    - `add_entry(gp_id: int, kind: str, on: date, note: str = "", photo: bytes | None = None, today: date | None = None) -> int`
    - `entries(gp_id: int) -> list[Entry]` (terbaru dulu; jika tanggal sama, id terbesar dulu)
  - Error validasi melempar `GardenError(ValueError)` dengan pesan bahasa Indonesia yang siap ditampilkan.

- [ ] **Step 1: Tulis tes yang gagal** di `tests/test_garden.py`:
  - `test_add_and_list_plant`
  - `test_add_entry_with_photo_saves_jpeg`: foto PNG kecil dari Pillow → file tersimpan di `root/photos/` dan `photo_path` relatif terhadap `root`
  - `test_add_entry_rejects_non_image`: `photo=b"bukan gambar"` → `GardenError`, dan tidak ada entri maupun file baru
  - `test_add_entry_rejects_oversized_photo`: `MAX_PHOTO_BYTES + 1` byte → `GardenError`
  - `test_add_entry_rejects_future_date`: `on = today + 1 hari` → `GardenError`
  - `test_add_entry_rejects_before_start`
  - `test_add_entry_rejects_unknown_kind`
  - `test_entries_newest_first`
  - `test_remove_plant_deletes_entries_and_photos`
  - `test_data_persists_across_instances`: membuat `GardenStore` baru di `root` yang sama tetap melihat data lama
- [ ] **Step 2:** Jalankan `pytest tests/test_garden.py -v`. Harapan: FAIL.
- [ ] **Step 3:** Implementasikan `airbloom/garden.py`. Foto divalidasi dengan `PIL.Image.open(...).verify()`, lalu dibuka ulang, diperkecil ke sisi terpanjang 1280 px, dan disimpan sebagai JPEG dengan nama `uuid4().hex + ".jpg"`. Foto ditulis dulu, baru baris database; jika penyimpanan ke database gagal, file foto dihapus. Foreign key `ON DELETE CASCADE` diaktifkan (`PRAGMA foreign_keys = ON`).
- [ ] **Step 4:** Jalankan `pytest -v`. Harapan: semua PASS.
- [ ] **Step 5:** Commit: `"Penyimpanan Kebunku dan foto progres"`

### Task 4: Pengingat siram

**Files:**
- Create: `airbloom/reminders.py`
- Test: `tests/test_reminders.py`

**Interfaces:**
- Consumes: `Plant` (Task 1), `GardenPlant`, `Entry` (Task 3)
- Produces: `@dataclass(frozen=True) class WateringStatus: next_on: date | None; days_overdue: int; message: str`, dan `watering_status(plant: Plant, gp: GardenPlant, entries: list[Entry], today: date) -> WateringStatus`

- [ ] **Step 1: Tulis tes yang gagal:**
  - `test_no_interval_returns_none_with_message`: `water_interval_days=None` → `next_on is None`, pesan `"Jadwal siram belum diketahui untuk tanaman ini."`
  - `test_never_watered_counts_from_start`: interval 2, mulai 10 Des, tanpa siram, hari ini 13 Des → `next_on == 12 Des`, `days_overdue == 1`
  - `test_uses_latest_siram_entry`: entri `pupuk` diabaikan
  - `test_due_today_message`: pesan `"Waktunya menyiram hari ini."`
  - `test_overdue_message`: pesan `"Terlambat 1 hari menyiram."`
  - `test_future_message`: pesan `"Siram berikutnya: 15 Des 2026."` (format tanggal Indonesia)
- [ ] **Step 2:** Jalankan tes. Harapan: FAIL.
- [ ] **Step 3:** Implementasikan. Ini aturan biasa, bukan AI. Nama bulan ditulis sendiri dalam bahasa Indonesia tanpa bergantung pada locale sistem.
- [ ] **Step 4:** Jalankan `pytest -v`. Harapan: semua PASS.
- [ ] **Step 5:** Commit: `"Pengingat siram"`

### Task 5: Draf 20 tanaman pertama beserta panduan bersumber

Ini pekerjaan data (oleh Claude), bukan kode.

**Files:**
- Create: `data/plants.json`, `data/guides/<id>.md` (20 file), `data/SUMBER.md` (daftar sumber dan lisensinya)

**Daftar awal (draf, boleh diganti pemilik proyek):**
- **Didukung dataset penyakit (diprioritaskan):** tomat, cabai (paprika/cabai besar), kentang, jagung, stroberi. Kentang dan jagung diberi `heat_tolerance` dan `locations` sesuai sumber. Jika tidak cocok untuk dataran rendah Jakarta, sumbernya ditulis apa adanya.
- **Sayur daun:** kangkung, bayam, sawi hijau, selada, pakcoy.
- **Herba:** kemangi, serai, daun bawang, seledri, jahe.
- **Hias:** lidah mertua, sirih gading, tapak dara, lili paris, kembang sepatu.

- [ ] **Step 1:** Untuk setiap tanaman, cari sumber dengan prioritas: Kementan/BPTP/balai penelitian, penyuluhan universitas, jurnal, lalu ensiklopedia botani bereputasi. Isi atribut hanya dari sumber; yang tidak ada ditulis `"unknown"`/`null`. `supported_by_disease_model` bernilai `true` hanya untuk 5 tanaman pertama.
- [ ] **Step 2:** Tulis panduan dengan 4 bagian wajib, setiap bagian dengan baris `Sumber:`. Bahasa Indonesia sederhana, tanpa dosis pestisida.
- [ ] **Step 3:** Jalankan `python scripts/check_data.py`. Harapan: tidak ada masalah, exit code 0.
- [ ] **Step 4:** Tulis `data/SUMBER.md`: setiap URL beserta tanggal akses dan catatan lisensi/hak cipta. Isi panduan adalah ringkasan dengan kata-kata sendiri, bukan salinan.
- [ ] **Step 5:** Commit: `"Draf 20 tanaman pertama dan panduan bersumber"`
- [ ] **Step 6: Titik periksa pemilik proyek.** Berhenti dan minta pemilik proyek memeriksa `plants.json` dan panduan. Koreksi dicatat sebagai commit terpisah.

### Task 6: Aplikasi Streamlit — Katalog dan Kebunku

**Files:**
- Create: `app/Home.py`, `app/pages/1_Katalog.py`, `app/pages/2_Kebunku.py`, `app/state.py`
- Test: `tests/test_app.py` (memakai `streamlit.testing.v1.AppTest`)

**Interfaces:**
- Consumes: `Catalog.load`, `Catalog.search`, `Catalog.guide` (Task 2); `GardenStore` dan `ENTRY_KINDS` (Task 3); `watering_status` (Task 4)
- Produces: `app/state.py` berisi `get_catalog() -> Catalog` (di-cache dengan `st.cache_resource`) dan `get_store() -> GardenStore`. Root data pengguna diambil dari env `AIRBLOOM_USER_DIR`, defaultnya `data/user`. Rencana 2–4 menambah halaman memakai fungsi yang sama.

Isi halaman:
- **Home:** satu kalimat penjelasan AirBloom, tombol ke Katalog dan Kebunku, dan daftar pengingat siram semua tanaman di Kebunku. Tanaman yang terlambat disiram tampil paling atas.
- **Katalog:** kotak cari; filter kelompok, tempat, dan cahaya; kartu tanaman (nama, kelompok, tempat, cahaya, tingkat kesulitan). Detail tanaman menampilkan panduan per bagian beserta tautan sumber, plus tombol "Tambah ke Kebunku" (isian nama panggilan dan tanggal mulai).
- **Kebunku:** daftar tanaman pengguna dengan status siram. Detail tanaman menampilkan formulir catatan (jenis, tanggal, catatan, foto opsional), timeline entri dengan foto terbaru di atas, dan tombol hapus yang meminta konfirmasi. Error `GardenError` ditampilkan dengan `st.error`, bukan sebagai traceback.

- [ ] **Step 1: Tulis tes yang gagal** di `tests/test_app.py`, dengan `AIRBLOOM_USER_DIR` diarahkan ke `tmp_path`:
  - `test_home_runs_without_exception`
  - `test_catalog_search_filters_results`: mengisi kotak cari `"cabe"` → hanya kartu cabai yang tampil
  - `test_kebunku_empty_state`: pesan `"Kebunku masih kosong. Tambahkan tanaman dari Katalog."`
  - `test_kebunku_shows_entry_after_add`: tanaman dan entri disiapkan lewat `GardenStore` → halaman memuat teks catatan dan status siram
- [ ] **Step 2:** Jalankan `pytest tests/test_app.py -v`. Harapan: FAIL.
- [ ] **Step 3:** Implementasikan halaman-halaman di atas. Halaman tidak berisi logika bisnis, semuanya memanggil `airbloom/`.
- [ ] **Step 4:** Jalankan `pytest -v`. Harapan: semua PASS.
- [ ] **Step 5: Uji manual.** Jalankan `streamlit run app/Home.py` lalu lakukan: cari "cabe" → buka detail → tambah ke Kebunku → catat siram dengan foto → upload file .txt (harus ditolak dengan pesan) → hapus tanaman (harus ada konfirmasi). Ambil screenshot ke `docs/screenshots/rencana-1/`.
- [ ] **Step 6:** Perbarui README (cara install dan menjalankan). Commit: `"Aplikasi Katalog dan Kebunku"`

---

## Selesai jika

- `pytest` semua lulus dan `python scripts/check_data.py` bersih.
- 20 tanaman sudah diperiksa pemilik proyek.
- Alur manual di Task 6 Step 5 berhasil dan screenshot tersimpan.
