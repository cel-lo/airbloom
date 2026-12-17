# Ringkasan angka untuk laporan

Dihasilkan otomatis oleh `scripts/build_report.py` dari `reports/*/metrics.json`. Jangan diedit tangan.
Label dan penilaian disusun oleh tim yang sama dengan pembuat sistem, jadi semua angka ini adalah **evaluasi internal**. Rincian dan batasan tiap komponen ada di `reports/<komponen>/RINGKASAN.md`.

| Komponen | Metrik | Nilai | Keterangan |
|---|---|---|---|
| Deteksi penyakit | Akurasi foto lab (PlantVillage test) | 99.4% | n=5333, macro-F1 0.99 |
| Deteksi penyakit | Akurasi foto lapangan (PlantDoc test) | 41.2% | n=136, macro-F1 0.40; uji silang, data tidak dipakai melatih |
| Deteksi penyakit | Foto lapangan yang berani dijawab | 14.7% | akurasi pada yang dijawab 50%; sisanya "belum yakin" |
| Deteksi penyakit | Waktu per foto (CPU, median) | 42 ms | ukuran model 16.4 MB |
| Master tanaman | Retrieval hit@3 (embedding) | 100% | MRR 0.94; 57 pertanyaan uji |
| Master tanaman | Jawaban menyebut sumber (ollama:qwen2.5:3b) | 97.6% | median 3.6 s per jawaban |
| Master tanaman | Jawaban menyebut sumber (ollama:qwen2.5:7b) | 100% | median 6.3 s per jawaban |
| Rekomendasi | Ketepatan membaca cerita (kata-kunci) | 98.9% | rata-rata 6 field, 30 deskripsi |
| Rekomendasi | Ketepatan membaca cerita (ollama:qwen2.5:3b) | 75.6% | rata-rata 6 field, 30 deskripsi |
| Rekomendasi | Ketepatan membaca cerita (ollama:qwen2.5:7b) | 92.2% | rata-rata 6 field, 30 deskripsi |
| Rekomendasi | NDCG@5 hybrid vs baseline | 0.65 vs 0.58 | P@5 0.65 vs 0.59 |
| Rekomendasi | Menang/seri/kalah vs baseline | 14/8/3 | per skenario, NDCG@5 |
| Efisiensi | Memori puncak: rekomendasi | 29 MB | muat 0.02 s, satu panggilan 0.07 ms |
| Efisiensi | Memori puncak: penyakit | 632 MB | muat 4.17 s, satu panggilan 16.54 ms |
| Efisiensi | Memori puncak: pencarian | 1597 MB | muat 10.08 s, satu panggilan 11.89 ms |
| Efisiensi | Memori otak qwen2.5:7b | 4903 MB | 84% di GPU |

![Grafik gabungan](grafik_gabungan.png)
