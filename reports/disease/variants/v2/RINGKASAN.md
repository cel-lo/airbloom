# Ringkasan evaluasi deteksi penyakit daun

Dihasilkan otomatis oleh `scripts/eval_disease.py`. Jangan diedit tangan.

| Data uji | Foto | Akurasi (tanpa info tanaman) | Akurasi (dengan info tanaman) | Macro-F1 (dengan info tanaman) |
|---|---|---|---|---|
| PlantVillage test (foto lab) | 5333 | 96.2% | 96.6% | 0.964 |
| PlantDoc test (foto lapangan) | 136 | 55.1% | 64.0% | 0.619 |

**Ambang penolakan:** 0.42, dipilih dari 358 foto PlantDoc train (`pd_cal`, tidak dipakai melatih model ini): ambang terkecil yang membuat foto yang dijawab minimal 80% benar.

- PlantDoc test: 62.5% foto dijawab, akurasi pada yang dijawab 71.8%.

**Penolakan per tanaman yang dipilih pengguna** (persen foto yang dijawab "belum yakin"):

| Diperiksa sebagai | Foto PlantDoc tanaman lain | Daun tanaman lain (PV) | Daun tanaman lain (PlantDoc) |
|---|---|---|---|
| cabai | 96.6% | 71.4% | 92.0% |
| jagung | 100.0% | 99.9% | 100.0% |
| kentang | 99.2% | 88.4% | 91.0% |
| stroberi | 100.0% | 90.8% | 83.0% |
| tomat | 94.0% | 85.7% | 86.0% |

Daun tanaman lain: PV n=1500, PlantDoc n=100. Keyakinan dihitung atas semua 21 kelas, jadi tidak bergantung pada jumlah kelas tiap tanaman.

- Waktu per foto di CPU: median 17 ms, p95 55 ms. Ukuran model 16.4 MB. (Hanya waktu model; belum termasuk membaca dan mengecilkan foto.)

Macro-F1 PlantDoc dirata-rata atas 16 kelas yang ada di PlantDoc test; lima kelas tidak punya padanan PlantDoc.

## Contoh salah di PlantDoc test

| File | Label | Prediksi | Keyakinan |
|---|---|---|---|
| 4825902504_5fa80b65b8_z.jpg | cabai-sehat | cabai-bercak-bakteri | 8% |
| y-pepper-plants-yellow-yellow-pepper-plants-yellow-leaves-green-veins-pepper-plants-yellow-veins.jpg | cabai-sehat | cabai-bercak-bakteri | 49% |
| IMG_42231.jpg | jagung-bercak-daun-abu | jagung-hawar-daun | 87% |
| rsz0803Figure6.jpg | jagung-bercak-daun-abu | jagung-hawar-daun | 91% |
| strom5.jpg | jagung-bercak-daun-abu | jagung-hawar-daun | 77% |

Grafik: `pv_vs_pd.png`, `confusion_pv.png`, `confusion_pd.png`, `coverage_pd.png`. Angka per kelas: `per_class.csv`.
