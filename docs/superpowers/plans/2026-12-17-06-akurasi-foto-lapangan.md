# Rencana 6 — Menaikkan Akurasi Foto Lapangan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Akurasi model penyakit di foto lapangan (PlantDoc test) naik dari 41%, diukur jujur di set uji yang sama dan tidak pernah dipakai memilih apa pun. Ini adalah "varian kedua" yang sudah direncanakan di desain (bagian 3.3).

**Spec:** `docs/design/2026-12-15-airbloom-ai-design.md` bagian 3.3 dan 4.

## Varian yang dibandingkan

| Varian | Data latih | Augmentasi | Epoch terbaik dipilih dengan |
|---|---|---|---|
| V0 (sekarang) | PlantVillage | standar | macro-F1 pv_val |
| V1 | PlantVillage | kuat (potong lebih kecil, perspektif, blur, warna, hapus acak) | macro-F1 pv_val |
| V2 | PlantVillage + pd_train (diulang 5×) | kuat | macro-F1 pd_cal |

- V1 menjawab pertanyaan "apakah augmentasi saja sudah cukup".
- V2 menjawab pertanyaan "seberapa besar foto lapangan membantu".

## Pembagian data PlantDoc (tanpa bocor)

- `pd_calib` (PlantDoc train, 1424 foto) dibagi per kelas menjadi `pd_train` 75% dan `pd_cal` 25%, dengan seed 42. `pd_calib` asli tetap utuh supaya V0 bisa diulang.
- **Duplikat mirip.** PlantDoc dikumpulkan dari web, jadi satu foto bisa muncul lagi dalam ukuran lain. Kemiripan diukur dengan dHash 64-bit. Ada dua aturan:
  - foto yang jarak Hamming-nya ≤ 6 dari foto `pd_test` mana pun dibuang;
  - foto yang saling mirip selalu masuk ke sisi yang sama (latih atau kalibrasi).
  Jumlah foto yang dibuang dicatat.
- `pd_test` tidak berubah dan hanya dipakai untuk angka akhir.

## Aturan memilih model untuk aplikasi (ditetapkan sebelum melihat hasil uji)

- Semua varian dievaluasi dengan ambang yang dipilih di `pd_cal`, lalu diuji di `pv_test` dan `pd_test` yang sama.
- Model aplikasi adalah varian dengan **macro-F1 (dengan info tanaman) tertinggi di `pd_cal`**, dengan syarat akurasi `pv_test` tidak turun lebih dari 2 poin dari V0. Angka `pd_test` hanya dilaporkan.

## Tugas

1. `airbloom/disease_data.py`: `dhash(path) -> int` dan `split_plantdoc(...)` (sadar kelompok mirip, membuang yang mirip dengan uji). Tes: foto yang di-resize terdeteksi mirip; kelompok tidak terbelah; foto mirip uji dibuang; hasil deterministik.
2. `scripts/split_plantdoc.py`: menulis `pd_train/` dan `pd_cal/` dari `pd_calib/`, beserta hitungan ke `reports/disease/plantdoc_split.json`.
3. `airbloom/vision.py`: `train_transform(strong=False)`. Tes: bentuk output tetap 3×224×224.
4. `scripts/train_disease.py`: opsi `--aug strong`, `--extra pd_train --extra-repeat 5`, `--select-on pd_cal`, dan `meta.trained_on` yang menyebut datanya. Tes asap diperluas dengan data tambahan.
5. `scripts/eval_disease.py`: opsi `--calib-split pd_cal`. Ditambah `scripts/compare_disease.py` yang menulis `reports/disease/VARIAN.md` dan grafik.
6. Latih V1 dan V2 di GPU (Ollama dibongkar dulu dari VRAM), evaluasi V0/V1/V2, pilih sesuai aturan, salin ke `models/disease`, perbarui laporan dan `build_report`, jalankan seluruh tes, lalu commit.
