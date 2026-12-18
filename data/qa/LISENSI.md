# Lisensi dan privasi: master tanaman

## Model yang dipakai

| Komponen | Model | Lisensi | Catatan |
|---|---|---|---|
| Otak lokal (cadangan) | Qwen2.5-7B-Instruct lewat Ollama (`qwen2.5:7b`) | Apache 2.0 | Boleh komersial. Butuh sekitar 5 GB; berjalan di GPU laptop pengembang. |
| Otak lokal ringan (pembanding) | Qwen2.5-3B-Instruct (`qwen2.5:3b`) | Qwen Research License | Hanya untuk riset/evaluasi non-komersial. Untuk laptop tanpa GPU: `OLLAMA_MODEL=qwen2.5:3b`. |
| Otak API (utama bila key diisi) | Gemini (`gemini-flash-latest`) | Ketentuan Gemini API Google | Dipakai lewat API key milik pemilik server (`AIRBLOOM_LLM=gemini`). |
| Pencarian makna | intfloat/multilingual-e5-small | MIT | Wang et al., 2024, "Multilingual E5 Text Embeddings: A Technical Report". |

Lisensi diperiksa pada 17 Desember 2026 dari halaman model di Hugging Face. Periksa ulang sebelum dipakai di luar tugas ini.

## Isi jawaban

Jawaban diutamakan dari panduan di `data/guides/`, panduan dasar berkebun `data/umum.md`, dan kartu penyakit di `data/disease/classes.json`, yang sumbernya tercatat di `data/SUMBER.md` dan `data/disease/LISENSI.md`. Bila tidak ada potongan panduan yang cocok, otak boleh menjawab dari pengetahuan umum dalam paragraf yang diawali "Dari pengetahuan umum (tanpa sumber):", dan aplikasi menampilkannya dengan tanda khusus. Set uji `data/qa/questions.jsonl` ditulis dari panduan yang sama dan diperiksa pemilik.

## Privasi

- **Mode lokal (Ollama, tanpa `GEMINI_API_KEY`):** pertanyaan, catatan Kebunku, dan hasil cek foto tidak keluar dari komputer. Bila `AIRBLOOM_LLM=ollama` dan kunci diisi, Gemini hanya dipakai sebagai cadangan saat Ollama mati. Isi `AIRBLOOM_LLM_BACKUP=none` di `.env` agar cadangan ini tidak pernah dipakai.
- **Mode Gemini (`AIRBLOOM_LLM=gemini`):** pertanyaan, tiga tanya-jawab terakhir, potongan panduan, profil tanaman, 5 catatan terakhir, dan hasil cek foto terakhir dikirim ke Google. Foto tidak dikirim. Bila Gemini gagal, Ollama di komputer sendiri yang menjawab.
- **Saran tanaman** memakai otak dan aturan cadangan yang sama. Cerita pengguna (dan untuk alasan: nama serta fakta tanaman dari katalog) ikut aturan di atas: tetap lokal di mode Ollama, dikirim ke Google hanya di mode Gemini atau saat cadangan dipakai. Cerita tidak disimpan ke disk.
- API key hanya ada di `.env` di server (tidak masuk git) dan tidak pernah ditampilkan ke pengguna.
