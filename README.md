# AirBloom AI

Asisten "master tanaman": rekomendasi tanaman, catatan perawatan (Kebunku), deteksi penyakit daun, dan tanya-jawab bersumber.

Desain: `docs/design/2026-12-15-airbloom-ai-design.md` · Tahapan: `docs/superpowers/plans/`

## Menjalankan

```powershell
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

Aplikasi demo:

```powershell
.venv\Scripts\python -m streamlit run app\Home.py
```

Buka http://localhost:8501. Data Kebunku tersimpan di `data/user/` (tidak masuk git). Periksa data tanaman dengan `.venv\Scripts\python scripts\check_data.py`.

## Deteksi penyakit daun

Model dilatih sendiri (EfficientNet-B0, transfer learning) untuk 21 kelas pada cabai, tomat, kentang, jagung, dan stroberi. Hasil evaluasi: `reports/disease/RINGKASAN.md`. Lisensi data: `data/disease/LISENSI.md`.

`pip install -r requirements.txt` memasang PyTorch versi CPU, dan itu cukup untuk menjalankan aplikasi. Untuk melatih ulang dengan GPU NVIDIA:

```powershell
.venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python -m pip install -r requirements-train.txt
.venv\Scripts\python scripts\prepare_disease_data.py --root D:\airbloom-data
.venv\Scripts\python scripts\train_disease.py --data D:\airbloom-data\disease
.venv\Scripts\python scripts\eval_disease.py --data D:\airbloom-data\disease
```

Unduhan sekitar 2,5 GB dan disimpan di folder `--root`. Bobot model disimpan di `models/disease/model.pt` (tidak masuk git). Jika file itu tidak ada, halaman Cek Foto menampilkan pesan "belum siap".

## Isi

- `airbloom/`: logika (skema tanaman, katalog, Kebunku, pengingat, kelas penyakit, metrik, inferensi model)
- `app/`: halaman Streamlit
- `data/plants.json`, `data/guides/`: basis pengetahuan; sumbernya di `data/SUMBER.md`
- `scripts/`: pemeriksa data, penyiapan data penyakit, training, evaluasi
- `reports/disease/`: angka dan grafik evaluasi (dihasilkan skrip)
- `tests/`: pytest
