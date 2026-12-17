# Rencana 5 — Katalog Lengkap + Bahan Laporan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Katalog naik dari 20 menjadi 31 tanaman, dengan sumber yang sama ketatnya. Semua evaluasi dijalankan ulang di atas katalog baru. Bahan laporan disiapkan: ringkasan angka dan grafik gabungan yang dibuat skrip, pengukuran memori, diagram arsitektur dan alur, serta satu tabel lisensi.

**Architecture:** Tidak ada modul aplikasi baru. Data baru masuk ke `data/plants.json` dan `data/guides/`. Ada dua skrip baru:
- `scripts/eval_efficiency.py` mengukur memori puncak tiap fitur. Setiap fitur dijalankan di proses terpisah, dan memori dibaca lewat ctypes `GetProcessMemoryInfo`, jadi tanpa dependensi baru. Memori Ollama dibaca dari `ollama ps`.
- `scripts/build_report.py` membaca `reports/*/metrics.json` lalu menulis `reports/LAPORAN_ANGKA.md` dan `reports/grafik_gabungan.png`.

Diagram ditulis sebagai Mermaid di `docs/laporan/diagram.md`, supaya bisa dibuat ulang, dan juga digambar di FigJam untuk diekspor ke laporan.

**Tech Stack:** Tidak ada dependensi baru. Matplotlib, ctypes, dan teks PDF yang dibaca dengan `pdftotext`.

**Spec:** `docs/design/2026-12-15-airbloom-ai-design.md` (bagian 3.1, 4 baris Efisiensi, 7, 9)

## Global Constraints

- Atribut yang tidak ada sumbernya diisi `null`/`unknown`. Tidak ada dosis pestisida atau pupuk kimia. Tidak ada klaim "tanaman membersihkan polusi".
- Aturan pengisian atribut sama dengan `data/SUMBER.md`:
  - `water_interval_days = 1` hanya untuk tanaman yang disebut JKT cocok untuk pot.
  - `difficulty` diambil dari tingkat perawatan NC.
  - `heat_tolerance = high` hanya jika NC mencantumkan Heat.
  - `days_to_harvest` hanya dari sumber Indonesia.
  - `lights` dipetakan dari label cahaya NC, atau dari JKT.
  - `mature_size_cm` = tinggi maksimum NC.
- Panduan ditulis dengan kata-kata sendiri. Setiap bagian punya baris `Sumber:`. File panduan memakai CRLF, sama seperti yang sudah ada.
- Angka laporan hanya dibaca dari `metrics.json`. Tidak ada angka yang diketik tangan.

## Tanaman baru (11)

| id | Kelompok | Sumber |
|---|---|---|
| terong, kacang-panjang, mentimun | sayur_buah | JKT (cocok untuk pot, panen bertahap) + NC |
| kunyit, mint | herba | NC |
| lidah-buaya, monstera, zamioculcas, bugenvil, puring, keladi | hias | NC |

Aglonema batal masuk karena halaman NC-nya 404.

## Tugas

1. **Katalog.** Tambah 11 entri dan 11 panduan, perbarui `SUMBER.md`, lalu pastikan `scripts/check_data.py` bersih. Tes rentang jumlah potongan di `tests/test_rag_corpus.py` disesuaikan dengan katalog baru. Tambah tes bahwa katalog berisi 25–35 tanaman dan setiap tanaman punya panduan.
2. **Label relevansi.** Tanaman baru yang cocok dengan skenario di `data/rec/descriptions.jsonl` diberi label. Ini draf, dan pemilik proyek memeriksanya. Setelah itu `eval_rec.py` dan `eval_rag.py` dijalankan ulang.
3. **Efisiensi.** Buat `scripts/eval_efficiency.py` yang menulis `reports/efficiency/metrics.json` dan `RINGKASAN.md`, berisi memori puncak dan waktu muat untuk: katalog + rekomendasi, model penyakit + 1 foto, embedder + 1 pencarian, dan otak Ollama. Fungsi pengurai `ollama ps` diuji.
4. **Ringkasan laporan.** Buat `scripts/build_report.py`. Fungsinya diuji dengan metrics tiruan. Keluarannya berisi tabel angka per komponen, grafik gabungan 2×2, dan catatan "evaluasi internal".
5. **Diagram dan lisensi.** Tulis `docs/laporan/diagram.md` yang berisi arsitektur, alur pengguna, dan alur tiap komponen AI, lalu gambar diagram yang sama di FigJam. Tulis `docs/laporan/LISENSI.md`: satu tabel untuk dataset, model, sumber teks, dan pustaka, dengan tautan ke berkas lisensi yang lebih rinci.
6. Jalankan seluruh tes, perbarui peta tahapan dan README, lalu commit.
