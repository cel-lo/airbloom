# Ringkasan evaluasi rekomendasi

Evaluasi internal: 30 deskripsi uji (`data/rec/descriptions.jsonl`). Kriteria acuan dan label relevansi disusun Claude dari panduan bersumber dan belum diperiksa pemilik proyek. Label ditulis sebelum kode pemeringkatan, tetapi setelah rumus skor direncanakan oleh penyusun yang sama.

## Membaca kriteria dari cerita

| Otak | Tempat | Cahaya | Waktu luang | Tujuan | Panas | Cepat panen | Rata-rata | Menebak | Tidak sah | Gagal → kata kunci | Median | p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kata-kunci | 97% | 97% | 100% | 100% | 100% | 100% | **99%** | 0 | 0 | 0 | 0.0 s | 0.0 s |
| ollama:qwen2.5:3b | 90% | 70% | 33% | 87% | 87% | 97% | **77%** | 24 | 4 | 0 | 2.8 s | 2.9 s |
| ollama:qwen2.5:7b | 87% | 93% | 87% | 100% | 97% | 93% | **93%** | 2 | 0 | 0 | 4.0 s | 4.3 s |

"Menebak" = field yang tidak disebut di cerita tetapi tetap diisi. "Tidak sah" = nilai di luar skema yang dibuang menjadi null. "Gagal → kata kunci" = jawaban otak tidak bisa dibaca sehingga dipakai pembaca kata kunci.

Catatan jujur: pola pembaca kata kunci ditulis sambil melihat 30 deskripsi ini, jadi angkanya optimistis (terlalu cocok dengan set uji). Bobot model LLM tidak dilatih dengan set uji, tetapi prompt dan pembaca jawabannya diperbaiki setelah melihat hasil di set uji ini, jadi angka LLM juga sedikit optimistis.

## Pemeringkatan (kriteria acuan, 25 skenario)

| Sistem | P@5 | NDCG@5 |
|---|---|---|
| Baseline: filter + abjad | 0.52 | 0.69 |
| Hybrid: filter + skor berbobot | 0.57 | 0.74 |

Bobot skor: kesulitan vs waktu luang 0.5, panas 0.3, cepat panen 0.2. Atribut yang tidak diketahui tidak mendapat poin.

Per skenario (NDCG@5), hybrid vs baseline: menang 10, seri 10, kalah 5. Sampelnya kecil, jadi selisih rata-rata di atas belum tentu bermakna.

## Ujung ke ujung (cerita → kriteria otak → peringkat)

| Otak | P@5 | NDCG@5 | Ditanya balik (keliru) | Tanya balik yang benar |
|---|---|---|---|---|
| kata-kunci | 0.52 | 0.68 | 2 | 5/5 |
| ollama:qwen2.5:3b | 0.42 | 0.55 | 6 | 1/5 |
| ollama:qwen2.5:7b | 0.42 | 0.53 | 5 | 5/5 |

## Alasan

Dari 107 alasan tanaman, jumlah yang diganti templat karena gagal penjaga fakta atau tidak terbaca:

- ollama:qwen2.5:3b: 107
- ollama:qwen2.5:7b: 5

Grafik: `extraction.png`, `ranking.png`. Dihasilkan ulang dengan `python scripts/eval_rec.py`.
