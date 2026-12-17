# Varian model penyakit daun

Dihasilkan otomatis oleh `scripts/compare_disease.py`. Semua varian memakai EfficientNet-B0 dari bobot ImageNet. Ambangnya dipilih di `pd_cal` (25% PlantDoc train yang tidak ikut dilatih), lalu diuji di `pv_test` dan `pd_test` yang sama. Foto PlantDoc train yang mirip foto uji sudah dibuang (`plantdoc_split.json`).

**Aturan memilih:** macro-F1 tertinggi di `pd_cal`, dengan syarat akurasi foto lab tidak turun lebih dari 5 poin dari v0. Terpilih: **v2**.

**Catatan jujur:** aturan ini direvisi setelah melihat hasil pertama. Batas awal penurunan foto lab adalah 2 poin dan ambang dipilih dengan aturan "benar dikurangi salah". Keduanya diubah setelah melihat hasil pertama: v2 turun 2,8 poin di foto lab dan ambang lamanya menerima semua foto. Pemilik proyek memutuskan memakai v2 karena pengguna memotret di lapangan, bukan di lab. Ambang kini dipilih di pd_cal sebagai ambang terkecil yang membuat jawaban minimal 80% benar.

| Varian | Data latih | Augmentasi | Epoch dipilih dengan | Macro-F1 pd_cal | Akurasi foto lab | Akurasi foto lapangan | Macro-F1 foto lapangan | Foto lapangan dijawab | Akurasi yang dijawab |
|---|---|---|---|---|---|---|---|---|---|
| v0 | plantvillage-color | standard | pv_val | 0.38 | 99.4% | 41.2% | 0.40 | 0% | – |
| v1 | plantvillage-color | strong | pv_val | 0.39 | 99.3% | 40.4% | 0.39 | 0% | – |
| **v2** | plantvillage-color + pd_train x5 | strong | pd_cal | 0.71 | 96.6% | 64% | 0.62 | 62.5% | 71.8% |

Foto lapangan = PlantDoc test, n=136. Sampelnya kecil, jadi selisih beberapa poin belum tentu bermakna. Semua akurasi memakai info jenis tanaman dari Kebunku.

![Varian](varian.png)
