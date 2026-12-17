# Ringkasan evaluasi deteksi penyakit daun

Dihasilkan otomatis oleh `scripts/eval_disease.py`. Jangan diedit tangan.

| Data uji | Foto | Akurasi (tanpa info tanaman) | Akurasi (dengan info tanaman) | Macro-F1 (dengan info tanaman) |
|---|---|---|---|---|
| PlantVillage test (foto lab) | 5333 | 99.4% | 99.4% | 0.992 |
| PlantDoc test (foto lapangan) | 136 | 30.9% | 41.2% | 0.404 |

**Ambang penolakan:** 0.99, dipilih dari 358 foto PlantDoc train (`pd_cal`, tidak dipakai melatih model ini): ambang terkecil yang membuat foto yang dijawab minimal 80% benar.

- PlantDoc test: 0.0% foto dijawab, akurasi pada yang dijawab 0.0%.

**Penolakan per tanaman yang dipilih pengguna** (persen foto yang dijawab "belum yakin"):

| Diperiksa sebagai | Foto PlantDoc tanaman lain | Daun tanaman lain (PV) | Daun tanaman lain (PlantDoc) |
|---|---|---|---|
| cabai | 100.0% | 100.0% | 100.0% |
| jagung | 100.0% | 100.0% | 100.0% |
| kentang | 100.0% | 100.0% | 100.0% |
| stroberi | 100.0% | 100.0% | 100.0% |
| tomat | 100.0% | 100.0% | 100.0% |

Daun tanaman lain: PV n=1500, PlantDoc n=100. Keyakinan dihitung atas semua 21 kelas, jadi tidak bergantung pada jumlah kelas tiap tanaman.

- Waktu per foto di CPU: median 18 ms, p95 58 ms. Ukuran model 16.4 MB. (Hanya waktu model; belum termasuk membaca dan mengecilkan foto.)

Macro-F1 PlantDoc dirata-rata atas 16 kelas yang ada di PlantDoc test; lima kelas tidak punya padanan PlantDoc.

## Contoh salah di PlantDoc test

| File | Label | Prediksi | Keyakinan |
|---|---|---|---|
| 00.jpg | cabai-bercak-bakteri | cabai-sehat | 2% |
| H5w92.jpg | cabai-bercak-bakteri | cabai-sehat | 26% |
| pepper-spot.jpg | cabai-bercak-bakteri | cabai-sehat | 19% |
| pepper_bacterial-spot_03_zoom.jpg | cabai-bercak-bakteri | cabai-sehat | 2% |
| IMG_42231.jpg | jagung-bercak-daun-abu | jagung-sehat | 24% |

Grafik: `pv_vs_pd.png`, `confusion_pv.png`, `confusion_pd.png`, `coverage_pd.png`. Angka per kelas: `per_class.csv`.
