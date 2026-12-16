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

## Isi

- `airbloom/`: logika (skema tanaman, katalog, Kebunku, pengingat)
- `app/`: halaman Streamlit
- `data/plants.json`, `data/guides/`: basis pengetahuan; sumbernya di `data/SUMBER.md`
- `tests/`: pytest
