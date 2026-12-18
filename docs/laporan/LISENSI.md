# Lisensi dan atribusi AirBloom (bahan bagian Ethics, Social Impact, Legal)

Ringkasan satu halaman. Rincian, kutipan ilmiah, dan catatan privasi ada di berkas yang ditautkan pada kolom terakhir. Diperiksa 17 Desember 2026. Periksa ulang sebelum dipakai di luar tugas kampus.

## Dataset dan teks

| Bahan | Lisensi / status | Dipakai untuk | Rincian |
|---|---|---|---|
| PlantVillage (konfigurasi `color`) | CC BY-SA 3.0 | Melatih dan menguji model penyakit (foto lab) | [data/disease/LISENSI.md](../../data/disease/LISENSI.md) |
| PlantDoc | CC BY 4.0 | 75% train ikut melatih model aplikasi, 25% train memilih ambang, test hanya untuk uji foto lapangan. | [data/disease/LISENSI.md](../../data/disease/LISENSI.md) |
| Panduan BPTP Jakarta dan BPTP Riau (Kementan) | Publikasi pemerintah, dikutip dan diringkas dengan kata-kata sendiri | Panduan tanam, siram, pupuk, umur panen sayuran | [data/SUMBER.md](../../data/SUMBER.md) |
| NC State Extension Plant Toolbox | Situs universitas, diringkas dengan atribusi per bagian | Atribut botani dan panduan 31 tanaman | [data/SUMBER.md](../../data/SUMBER.md) |
| Kartu penyakit (NC State, U. Minnesota, UC IPM, UF/IFAS) | Diringkas dengan atribusi per kelas | Teks hasil Cek Foto | [data/disease/LISENSI.md](../../data/disease/LISENSI.md) |
| Set uji (57 pertanyaan, 30 deskripsi, label relevansi) | Disusun tim untuk tugas ini | Evaluasi internal | [data/qa/](../../data/qa/), [data/rec/](../../data/rec/) |

## Model

| Model | Lisensi | Peran | Rincian |
|---|---|---|---|
| EfficientNet-B0, bobot ImageNet (torchvision) | Kode BSD-3; bobot ImageNet untuk riset/non-komersial | Titik awal transfer learning | [data/disease/LISENSI.md](../../data/disease/LISENSI.md) |
| Model penyakit AirBloom (`models/disease/model.pt`) | Turunan PlantVillage (CC BY-SA 3.0) dan PlantDoc (CC BY 4.0), jadi dibagikan dengan CC BY-SA 3.0 dan atribusi keduanya | Cek Foto | [data/disease/LISENSI.md](../../data/disease/LISENSI.md) |
| Qwen2.5-7B-Instruct (Ollama) | Apache 2.0 | Otak lokal, cadangan Gemini | [data/qa/LISENSI.md](../../data/qa/LISENSI.md) |
| Qwen2.5-3B-Instruct (Ollama) | Qwen Research License (non-komersial) | Pembanding ringan | [data/qa/LISENSI.md](../../data/qa/LISENSI.md) |
| Gemini (`gemini-flash-latest`) | Ketentuan Gemini API Google | Otak utama bila key diisi; key hanya di server | [data/qa/LISENSI.md](../../data/qa/LISENSI.md) |
| intfloat/multilingual-e5-small | MIT | Pencarian panduan | [data/qa/LISENSI.md](../../data/qa/LISENSI.md) |

## Pustaka dan alat

Lisensi dibaca dari metadata paket yang terpasang.

| Pustaka | Versi terpasang | Lisensi |
|---|---|---|
| FastAPI / Uvicorn | 0.168 / 0.58 | MIT / BSD-3-Clause |
| React / Vite | 19.3 / 8.4 | MIT / MIT |
| lucide-react (ikon) | 1.94 | ISC |
| three.js (file lokal) | 0.187 | MIT |
| Streamlit (versi aplikasi pertama, masih bisa dijalankan) | 1.68 | Apache 2.0 |
| PyTorch / torchvision | 2.11 / 0.26 | BSD-3-Clause / BSD |
| sentence-transformers / transformers | 6.3 / 5.27 | Apache 2.0 |
| NumPy | 2.5 | BSD-3-Clause (beserta komponen 0BSD, MIT, Zlib, CC0) |
| Matplotlib | 3.11 | Matplotlib License (berbasis PSF) |
| Pillow | 13.0 | MIT-CMU |
| Ollama | 0.40 | MIT |

## Prinsip yang dipegang

- Gambar dataset tidak didistribusikan ulang dan tidak masuk git. Skrip mengunduhnya dari sumber aslinya.
- Data pengguna (`data/user/`: catatan, foto, `garden.db`) tidak pernah masuk git. Cerita di Saran Tanaman tidak disimpan ke disk.
- Di mode lokal (tanpa `GEMINI_API_KEY`), pertanyaan dan catatan tidak keluar dari komputer. Bila kunci diisi, Gemini menjadi otak utama dan pertanyaan, potongan panduan, tiga tanya-jawab terakhir, serta cerita di halaman Saran dikirim ke Google. Aturan rincinya ada di [data/qa/LISENSI.md](../../data/qa/LISENSI.md).
- Tidak ada dosis pestisida atau pupuk kimia. Tidak ada klaim tanaman membersihkan polusi. Diagnosis selalu disebut kemungkinan, bukan kepastian.
