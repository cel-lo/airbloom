# AirBloom AI — Peta Tahapan

Desain: `docs/design/2026-12-15-airbloom-ai-design.md`

Desainnya mencakup beberapa subsistem yang masing-masing bisa diuji sendiri, jadi pekerjaannya dipecah menjadi beberapa rencana. Setiap rencana selesai dengan software yang jalan dan teruji, termasuk evaluasi komponennya. Rencana berikutnya baru ditulis rinci saat rencana sebelumnya selesai, supaya bisa memakai apa yang sudah dipelajari.

| # | Rencana | Hasil | Status |
|---|---|---|---|
| 1 | Fondasi: basis pengetahuan + Kebunku | Skema dan validator data tanaman, 20 tanaman pertama beserta panduan bersumber, katalog yang bisa dijelajah per kelompok, Kebunku dengan catatan progres + foto + pengingat siram | Rinci: `2026-12-16-01-fondasi-kebunku.md` |
| 2 | **Deteksi penyakit daun** | Pemeriksaan lisensi dataset, training di GPU laptop (PlantVillage; PlantDoc sebagai uji lapangan), metrik dan grafik, modul inferensi dengan masking per jenis tanaman dan ambang penolakan, halaman Cek Foto | Selesai: `2026-12-16-02-deteksi-penyakit.md`, hasil di `reports/disease/RINGKASAN.md` |
| 3 | Master tanaman (RAG) | Pemotongan dan indeks panduan, pemilih LLM (Ollama/Gemini), konteks dari Kebunku dan cek foto, 50 pertanyaan uji, evaluasi lokal vs API | Kode selesai ([rencana](2026-12-17-03-master-tanaman.md), [hasil](../../../reports/rag/RINGKASAN.md)); menunggu key Gemini dan penilaian manual |
| 4 | Rekomendasi | Ekstraksi kriteria dari teks bebas, filter dan pemeringkatan, baseline, 30 deskripsi uji, label relevansi, Precision@5/NDCG | Selesai ([rencana](2026-12-17-04-rekomendasi.md), [hasil](../../../reports/rec/RINGKASAN.md)); label relevansi menunggu diperiksa pemilik |
| 5 | Katalog lengkap + bahan laporan | Katalog 25–35 tanaman, diagram arsitektur dan alur, grafik gabungan, catatan lisensi, ringkasan angka untuk laporan | Selesai ([rencana](2026-12-17-05-katalog-laporan.md), [angka](../../../reports/LAPORAN_ANGKA.md)); 31 tanaman, label tanaman baru menunggu diperiksa pemilik |
| 6 | Bonus | ISPU, fine-tuning LoRA, varian model kedua | Varian model kedua selesai ([rencana](2026-12-17-06-akurasi-foto-lapangan.md), [varian](../../../reports/disease/VARIAN.md)): foto lapangan 41% → 64%. ISPU dan LoRA belum |

Penulisan proposal PKM, laporan evaluasi, slide, dan video menyusul sebagai rangkaian rencana terpisah.

## Lingkungan yang sudah dicek (16 Desember 2026)

- Python 3.14.5 dan git 2.55 sudah ada.
- GPU: NVIDIA RTX 3050 Laptop 6 GB. Model LLM 3B muat penuh di GPU; model 7B versi kuantisasi 4-bit hampir penuh. Training CNN kecil juga mungkin dilakukan di laptop, dengan Colab sebagai cadangan.
- Ollama belum terpasang (dibutuhkan di rencana 3).
