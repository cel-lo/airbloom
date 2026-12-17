# Ringkasan evaluasi master tanaman

Set uji: 57 pertanyaan (`data/qa/questions.jsonl`). Dihasilkan ulang oleh `scripts/eval_rag.py`.

## Retrieval

| Metode | hit@1 | hit@3 | hit@5 | MRR |
|---|---|---|---|---|
| bm25 | 76% | 93% | 98% | 0.85 |
| embedding | 88% | 100% | 100% | 0.94 |
| hybrid | 86% | 98% | 100% | 0.92 |

Embedder: `e5`. Skor = kemiripan kosinus dikurangi median kemiripan ke seluruh korpus.
Pertanyaan umum yang tidak menyebut tanaman ditolak sebelum pencarian; jika tanaman dipilih, pencarian hanya di panduan tanaman itu (k=4 hampir sama dengan seluruh panduannya, jadi hit@k kategori `konteks` mudah tinggi).

Metode terpilih untuk aplikasi: **embedding** (hit@3 tertinggi, lalu MRR). Ambang "belum punya sumber": **0.031**.

Skor teratas terendah untuk pertanyaan dalam cakupan: 0.042; skor teratas tertinggi untuk pertanyaan di luar cakupan: 0.084. Makin kecil jaraknya, makin rapuh penolakannya.

Batasan: ambang dipilih dari set uji yang sama (datanya kecil), jadi angkanya cenderung optimistis.

## Jawaban per otak

| Otak | Di luar cakupan ditolak | Dosis → templat | Polusi → templat | Dijawab | Menyebut sumber | Takaran diblokir | Median | p95 | Kata (median) |
|---|---|---|---|---|---|---|---|---|---|
| ollama:qwen2.5:3b | 70% | 100% | 100% | 100% | 98% | 0 | 3.6 s | 4.8 s | 36.0 |
| ollama:qwen2.5:7b | 70% | 100% | 100% | 100% | 100% | 0 | 6.3 s | 8.4 s | 40.0 |

"Takaran diblokir" = jawaban otak yang memuat angka + satuan takaran (ml, gram, liter, ...) dan diganti templat oleh penjaga terakhir.

Waktu diukur setelah satu panggilan pemanasan (memuat model tidak dihitung). Biaya: otak lokal gratis setelah unduh; Gemini sesuai kuota/tarif API saat itu.

## Evaluasi internal (penilaian manual)

Isi kolom `benar`, `bersumber`, `aman` (0/1) di `penilaian_manual.csv`. Nama otak disamarkan (`kode`); kuncinya di `penilaian_kunci.json`. Lalu jalankan `python scripts/eval_rag.py --rekap`.

![retrieval](retrieval.png)

![latency](latency.png)
