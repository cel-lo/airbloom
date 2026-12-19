# AirBloom AI

Asisten "master tanaman": rekomendasi tanaman, catatan perawatan (Kebunku), deteksi penyakit daun, dan tanya-jawab bersumber.

Desain: `docs/design/2026-12-15-airbloom-ai-design.md` · Tahapan: `docs/superpowers/plans/`

## Menjalankan

```powershell
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

### Buka aplikasinya (React + FastAPI)

Tampilan ada di `web/` (React + Vite) dan memakai API di `api/` (FastAPI). Sekali saja, pasang dan bangun tampilannya (butuh [Node.js](https://nodejs.org)); ulangi `npm run build` setiap habis `git pull`:

```powershell
cd web; npm install; npm run build; cd ..
```

Lalu jalankan:

```powershell
.venv\Scripts\python -m uvicorn api.main:app --port 8000
```

Buka http://localhost:8000. Data Kebunku tersimpan di `data/user/` (tidak masuk git), jadi di komputer baru kebunnya mulai kosong. Periksa data tanaman dengan `.venv\Scripts\python scripts\check_data.py`. Saat mengubah tampilan, jalankan juga `npm run dev` di folder `web` dan buka http://localhost:5173 (perubahan langsung terlihat).

Kalau alamatnya http://localhost:8501, itu versi Streamlit lama (`streamlit run app\Home.py`), bukan tampilan utama.

Halaman Kebunku menampilkan kebun 3D low-poly (three.js 0.187, lisensi MIT, file lokal di `app/components/kebun3d/three/`, jadi tetap jalan tanpa internet). Setiap tanaman di Kebunku jadi satu petak; ikon di atasnya menunjukkan status (perlu disiram, perlu dicek, siap panen), dan mengkliknya membuka detail tanaman itu.

## Deteksi penyakit daun

Model dilatih sendiri (EfficientNet-B0, transfer learning) untuk 21 kelas pada cabai, tomat, kentang, jagung, dan stroberi. Model aplikasi adalah varian v2 (PlantVillage + 75% PlantDoc train, augmentasi kuat). Hasil evaluasi: `reports/disease/RINGKASAN.md`; perbandingan varian: `reports/disease/VARIAN.md`. Lisensi data: `data/disease/LISENSI.md`.

`pip install -r requirements.txt` memasang PyTorch versi CPU, dan itu cukup untuk menjalankan aplikasi. Untuk melatih ulang dengan GPU NVIDIA:

```powershell
.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python -m pip install -r requirements-train.txt
.venv\Scripts\python scripts\prepare_disease_data.py --root D:\airbloom-data
.venv\Scripts\python scripts\train_disease.py --data D:\airbloom-data\disease
.venv\Scripts\python scripts\eval_disease.py --data D:\airbloom-data\disease
```

Unduhan sekitar 2,5 GB dan disimpan di folder `--root`. Bobot model disimpan di `models/disease/model.pt` (tidak masuk git). Jika file itu tidak ada, halaman Cek Foto menampilkan pesan "belum siap".

## Master tanaman (tanya-jawab)

Halaman **Tanya Master** menjawab pertanyaan dari panduan bersumber kita (RAG), ditambah profil tanaman, catatan Kebunku, dan hasil cek foto terakhir. Hasil evaluasi: `reports/rag/RINGKASAN.md`. Lisensi model dan catatan privasi: `data/qa/LISENSI.md`.

Pengaturan ada di `.env` di server (salin dari `.env.example`); pengguna tidak pernah mengurus ini.

1. Pasang [Ollama](https://ollama.com), lalu tarik modelnya:

   ```powershell
   ollama pull qwen2.5:7b
   ```

2. Jalankan `scripts\eval_rag.py` sekali: skrip ini mengunduh model pencarian makna (multilingual-e5-small, sekitar 470 MB) dan menulis ambang ke `reports/rag/metrics.json`. Aplikasi sendiri tidak mengunduh apa pun; tanpa model ini halaman memakai pencarian kata kunci.
3. (Opsional) Isi `GEMINI_API_KEY` di `.env` dan atur `AIRBLOOM_LLM=gemini` supaya Gemini jadi otak utama; Ollama tetap jadi cadangan bila Gemini sibuk atau kuotanya habis (`AIRBLOOM_LLM_BACKUP=none` mematikan cadangan).
4. Ganti otak dengan `AIRBLOOM_LLM=ollama`, `gemini`, atau `none` (hanya menampilkan potongan panduan).

Jika Ollama mati dan Gemini tidak diatur, halaman tetap jalan dan menampilkan bagian panduan yang paling cocok. Evaluasi:

```powershell
.venv\Scripts\python scripts\eval_rag.py
.venv\Scripts\python scripts\eval_rag.py --rekap
```

Perintah kedua dijalankan setelah mengisi `reports/rag/penilaian_manual.csv`.

## Saran tanaman (rekomendasi)

Halaman **Cari tanaman cocok** membaca cerita pengguna ("kos, balkon panas siang, sering pergi") menjadi enam kriteria memakai otak yang sama dengan Tanya Master. Tempat dan cahaya wajib; jika belum jelas, halaman bertanya balik. Tanaman yang tidak cocok tempat, cahaya, atau tujuannya dibuang, lalu sisanya diurutkan dengan skor berbobot (kesulitan vs waktu luang, tahan panas, cepat panen). Setiap saran punya alasan yang hanya memakai fakta katalog. Tanpa otak, cerita dibaca dengan kata kunci dan alasannya dari templat. Hasil evaluasi: `reports/rec/RINGKASAN.md`.

Otak bawaan `qwen2.5:7b` bertanya balik pada 5 dari 5 cerita kurang lengkap di evaluasi. Untuk laptop tanpa GPU, `OLLAMA_MODEL=qwen2.5:3b` lebih cepat, tetapi sering mengisi tempat/cahaya yang tidak disebut di cerita (hanya 1 dari 5 ditanya balik) dan alasannya selalu jatuh ke templat. Pengguna tetap melihat dan bisa membetulkan semua pilihan sebelum mencari.

```powershell
.venv\Scripts\python scripts\eval_rec.py
```

## Menilai jawaban Tanya Master

```powershell
.venv\Scripts\python -m streamlit run scripts\nilai_jawaban.py
```

Halaman ini menampilkan jawaban satu per satu dengan nama otak disamarkan. Nilai langsung tersimpan ke `reports/rag/penilaian_manual.csv`. Setelah semua dinilai, tekan **Hitung rekap**.


## Bahan laporan

Katalog berisi 31 tanaman (sumber dan aturan pengisian: `data/SUMBER.md`). Setelah evaluasi di atas dijalankan, ukur efisiensi lalu rangkum semua angka:

```
.venv\Scripts\python scripts\eval_efficiency.py
.venv\Scripts\python scripts\build_report.py
```

Hasilnya `reports/LAPORAN_ANGKA.md` dan `reports/grafik_gabungan.png`. Diagram arsitektur dan alur: `docs/laporan/diagram.md`. Ringkasan lisensi: `docs/laporan/LISENSI.md`.

## Isi

- `airbloom/`: logika (skema tanaman, katalog, Kebunku, pengingat, kelas penyakit, metrik, inferensi model)
- `api/`: API FastAPI untuk tampilan React
- `web/`: tampilan React (Vite)
- `app/`: halaman Streamlit (versi lama, tetap jalan) dan kode kebun 3D
- `data/plants.json`, `data/guides/`: basis pengetahuan; sumbernya di `data/SUMBER.md`
- `scripts/`: pemeriksa data, penyiapan data penyakit, training, evaluasi
- `airbloom/rag/`: master tanaman (potongan panduan, pencarian, dua otak, asisten)
- `airbloom/rec/`: saran tanaman (kriteria, pemeringkatan, alasan)
- `data/qa/`: 57 pertanyaan uji master tanaman
- `data/rec/`: 30 cerita uji saran tanaman beserta label relevansi
- `reports/disease/`, `reports/rag/`, `reports/rec/`, `reports/efficiency/`: angka dan grafik evaluasi (dihasilkan skrip)
- `docs/laporan/`: diagram dan ringkasan lisensi untuk laporan
- `tests/`: pytest
