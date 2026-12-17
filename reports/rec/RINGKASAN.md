# Ringkasan evaluasi rekomendasi

Evaluasi internal: 30 deskripsi uji (`data/rec/descriptions.jsonl`). Kriteria acuan dan label relevansi disusun Claude dari panduan bersumber dan diperiksa pemilik proyek. Label ditulis sebelum rumus skor dibuat, tetapi penyusun dan penilai tetap orang yang sama.

## Membaca kriteria dari cerita

| Otak | Tempat | Cahaya | Waktu luang | Tujuan | Panas | Cepat panen | Rata-rata | Menebak | Tidak sah | Gagal → kata kunci | Median | p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kata-kunci | 93% | 97% | 100% | 100% | 100% | 100% | **98%** | 0 | 0 | 0 | 0.0 s | 0.0 s |
| ollama:qwen2.5:3b | 87% | 63% | 33% | 87% | 87% | 93% | **75%** | 27 | 5 | 0 | 2.8 s | 2.9 s |
| ollama:qwen2.5:7b | 87% | 93% | 87% | 100% | 97% | 93% | **93%** | 2 | 0 | 0 | 3.9 s | 4.0 s |

"Menebak" = field yang tidak disebut di cerita tetapi tetap diisi. "Tidak sah" = nilai di luar skema yang dibuang menjadi null. "Gagal → kata kunci" = jawaban otak tidak bisa dibaca sehingga dipakai pembaca kata kunci.

Catatan jujur: pola pembaca kata kunci ditulis sambil melihat 30 deskripsi ini, jadi angkanya optimistis (terlalu cocok dengan set uji). Otak LLM tidak pernah melihat set uji.

## Pemeringkatan (kriteria acuan, 25 skenario)

| Sistem | P@5 | NDCG@5 |
|---|---|---|
| Baseline: filter + abjad | 0.52 | 0.69 |
| Hybrid: filter + skor berbobot | 0.57 | 0.74 |

Bobot skor: kesulitan vs waktu luang 0.5, panas 0.3, cepat panen 0.2. Atribut yang tidak diketahui tidak mendapat poin.

## Ujung ke ujung (cerita → kriteria otak → peringkat)

| Otak | P@5 | NDCG@5 | Ditanya balik |
|---|---|---|---|
| kata-kunci | 0.52 | 0.68 | 2 |
| ollama:qwen2.5:3b | 0.42 | 0.55 | 6 |
| ollama:qwen2.5:7b | 0.42 | 0.53 | 5 |

## Alasan

Dari 107 alasan tanaman, jumlah yang diganti templat karena gagal penjaga fakta atau tidak terbaca:

- ollama:qwen2.5:3b: 107
- ollama:qwen2.5:7b: 0

Grafik: `extraction.png`, `ranking.png`. Dihasilkan ulang dengan `python scripts/eval_rec.py`.
