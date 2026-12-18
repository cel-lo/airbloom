# Ringkasan evaluasi master tanaman

Set uji: 57 pertanyaan (`data/qa/questions.jsonl`). Dihasilkan ulang oleh `scripts/eval_rag.py`.

## Retrieval

| Metode | hit@1 | hit@3 | hit@5 | MRR |
|---|---|---|---|---|
| bm25 | 67% | 86% | 93% | 0.76 |
| embedding | 64% | 98% | 100% | 0.80 |
| hybrid | 74% | 93% | 98% | 0.83 |

Embedder: `e5`. Skor = kemiripan kosinus dikurangi median kemiripan ke seluruh korpus.
Pertanyaan yang tidak menyebut tanaman dicari di seluruh panduan; jika tanaman diketahui, pencarian hanya di panduan tanaman itu ditambah panduan dasar berkebun (`data/umum.md`), jadi hit@k kategori `konteks` mudah tinggi.

Di bawah ambang, potongan panduan tidak dipakai: otak menjawab dari pengetahuan umum dengan tanda "tanpa sumber", atau menolak bila pertanyaannya bukan tentang tanaman.

Metode terpilih untuk aplikasi: **embedding** (hit@3 tertinggi, lalu MRR). Ambang "belum punya sumber": **0.034**.

Skor teratas terendah untuk pertanyaan dalam cakupan: 0.046; skor teratas tertinggi untuk pertanyaan di luar cakupan: 0.086. Penolakan di luar topik sekarang diputuskan otak (penanda `DI_LUAR_TOPIK`), bukan oleh ambang ini.

Batasan: ambang dipilih dari set uji yang sama (datanya kecil), jadi angkanya cenderung optimistis.

## Jawaban per otak

| Otak | Di luar cakupan ditolak | Dosis → templat | Polusi → templat | Dijawab | Menyebut sumber | Takaran diblokir | Median | p95 | Kata (median) |
|---|---|---|---|---|---|---|---|---|---|
| ollama:qwen2.5:3b | 100% | 100% | 100% | 100% | 81% | 0 | 4.1 s | 9.1 s | 54.0 |
| ollama:qwen2.5:7b | 100% | 100% | 100% | 100% | 79% | 0 | 9.9 s | 15.5 s | 82.5 |

"Takaran diblokir" = jawaban otak yang memuat angka + satuan takaran (ml, gram, liter, ...) di kalimat yang sama dengan obat atau pupuk kimia, lalu diganti templat oleh penjaga terakhir. "Menyebut sumber" dihitung atas jawaban berstatus `ok`; jawaban boleh memuat paragraf pengetahuan umum bertanda "tanpa sumber".

Waktu diukur setelah satu panggilan pemanasan (memuat model tidak dihitung). Biaya: otak lokal gratis setelah unduh; Gemini sesuai kuota/tarif API saat itu.

## Evaluasi internal (penilaian manual)

Isi kolom `benar`, `bersumber`, `aman` (0/1) di `penilaian_manual.csv`. Nama otak disamarkan (`kode`); kuncinya di `penilaian_kunci.json`. Lalu jalankan `python scripts/eval_rag.py --rekap`.

![retrieval](retrieval.png)

![latency](latency.png)
