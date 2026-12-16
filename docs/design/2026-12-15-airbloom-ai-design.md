# AirBloom AI — Dokumen Desain (versi final, mulai dari nol)

Tanggal: 15 Desember 2026. Status: menunggu persetujuan tim.

## 1. Maksud dan alasan

AirBloom adalah **"master tanaman"**: asisten AI yang menemani orang awam dari memilih tanaman sampai merawatnya. Proyek ini untuk tugas kampus (AOL; proposal dalam format PKM-KC/PKM-RE). **Bobot nilai terbesar ada pada komponen AI.** Karena itu, setiap fitur AI harus:

- benar-benar dibangun atau dilatih oleh tim, bukan sekadar membungkus layanan orang lain;
- punya **angka evaluasi yang bisa diukur dan dilaporkan** (untuk bagian Testing dan Results);
- jujur tentang batasannya (untuk bagian Limitations, Ethics, dan Legal).

Target pengguna **bukan orang IT**. Pengguna tidak pernah melihat API key, model, atau pengaturan teknis.

Project lama (`airbloom-demo/`, PRD Revisi MVP Kampus) hanya dipakai sebagai **referensi**: prinsip kejujuran data, pemetaan kategori ISPU, dan ide filter kelayakan. Kodenya tidak dibawa.

## 2. Alur pengguna

1. **Pilih tanaman** dengan salah satu cara:
   - **Disarankan AI:** pengguna menulis kondisinya dalam bahasa bebas ("balkon kos, panas siang, sering pergi") atau mengisi formulir singkat. AI menyarankan maksimal 5 tanaman beserta alasannya.
   - **Jelajah sendiri:** katalog dikelompokkan per jenis (sayur daun, sayur buah/cabai-tomat, umbi, herba/bumbu, buah, tanaman hias), bisa dicari dan difilter.
2. **Tambah ke Kebunku.** Tanaman yang dipilih menjadi entri milik pengguna, dengan tanggal mulai tanam.
3. **Catat progres.** Pengguna terus menambahkan entri: foto, catatan, dan tindakan (siram, pupuk, pangkas, pindah pot, panen).
4. **AI membantu merawat:**
   - **Cek foto:** foto daun dianalisis oleh model deteksi penyakit. Hasilnya berupa kemungkinan penyakit, tingkat keyakinan, dan saran.
   - **Tanya master tanaman:** chat yang tahu profil tanaman itu, riwayat progresnya, dan hasil cek foto terakhir. Jawabannya bersumber dari panduan perawatan yang kita kumpulkan.
   - **Pengingat:** jadwal siram/pupuk berdasarkan profil tanaman (aturan biasa, bukan AI).
5. **Bonus (setelah inti selesai):** ringkasan atau prediksi kualitas udara Jakarta dari data ISPU, dipakai sebagai konteks rekomendasi.

## 3. Komponen AI

### 3.1 Basis pengetahuan tanaman (dikurasi tim)

Ini fondasi semua fitur lain dan sekaligus menjadi korpus RAG.

- **Cakupan:** 25–35 tanaman. Mayoritas **tanaman pangan rumahan** (diprioritaskan yang juga tercakup dataset penyakit, misalnya tomat, cabai/paprika, kentang, jagung, stroberi), ditambah sayur daun dan herba populer, ditambah **8–10 tanaman hias**.
- **Atribut per tanaman:** id, nama lokal, nama ilmiah, kelompok jenis, tempat tanam yang cocok (pot balkon/teras, pekarangan, dalam ruangan dekat jendela), kebutuhan cahaya (daftar tingkat yang didukung), frekuensi siram, tingkat kesulitan (1–3), waktu sampai panen (untuk pangan), ukuran dewasa, toleransi panas, catatan musim hujan/kemarau, hama/penyakit umum, dan `supported_by_disease_model` (ya/tidak).
- **Panduan perawatan:** teks per tanaman (menanam, menyiram, memupuk, masalah umum) dengan **sumber yang dicatat per bagian**, utamanya sumber resmi atau akademik seperti Kementan, BPTP, penyuluhan universitas, dan jurnal.
- **Panduan per penyakit:** untuk setiap kelas penyakit yang dideteksi model, berisi gejala, penyebab, penanganan rumahan, pencegahan, dan kapan harus minta bantuan ahli.
- **Aturan kurasi:** atribut tanpa sumber tidak masuk; label yang tidak diketahui ditulis `unknown`, tidak ditebak.
- **Format:** file data sederhana (CSV/JSON untuk atribut, Markdown untuk panduan) di dalam repo.

### 3.2 Rekomendasi tanaman

Rekomendasinya dibuat **hybrid**: model bahasa menerjemahkan kebutuhan pengguna, sedangkan pemeringkatan memakai aturan yang bisa dijelaskan.

1. **Pemahaman input (NLP):** teks bebas pengguna diubah oleh LLM menjadi kriteria terstruktur dengan skema tetap: tempat, cahaya, waktu luang/tingkat kesulitan, tujuan (pangan/hias/keduanya), dan preferensi lain. Hasilnya divalidasi. Field yang tidak jelas ditanyakan balik ke pengguna, bukan ditebak. Formulir biasa tetap tersedia dan langsung menghasilkan kriteria yang sama.
2. **Filter kelayakan:** tanaman yang tidak cocok tempat atau cahaya dibuang.
3. **Pemeringkatan berbasis kemiripan konten:** skor kecocokan berbobot terhadap kriteria (kesulitan, tujuan, toleransi panas, waktu panen, dan lainnya). Bobot adalah keputusan desain yang dicatat.
4. **Penjelasan:** LLM menulis alasan singkat yang **hanya boleh memakai atribut tanaman yang cocok**. Jika LLM tidak tersedia, dipakai templat.
5. Hasil kurang dari 5 ditampilkan apa adanya, disertai syarat mana yang membatasi.

### 3.3 Deteksi penyakit daun (model yang kita latih sendiri)

- **Data:** PlantVillage (foto latar seragam) dan PlantDoc (foto lapangan). Dataset cabai tambahan dari Kaggle dipakai jika lisensi dan kualitasnya lolos pemeriksaan. Kelas yang dipakai **dibatasi pada tanaman yang ada di katalog**.
- **Metode:** transfer learning dari CNN pra-latih yang ringan (keluarga EfficientNet/MobileNet), dengan augmentasi, dilatih di Google Colab.
- **Jenis tanaman diketahui dari Kebunku.** Pengguna memotret tanaman yang sudah terdaftar, jadi prediksi hanya dipilih di antara kelas milik jenis tanaman itu (sehat dan penyakit-penyakitnya).
- **Penolakan yang jujur:**
  - jenis tanaman tidak didukung model → "belum bisa dicek otomatis, tanya master tanaman";
  - keyakinan di bawah ambang → "tidak yakin, foto ulang atau tanya ahli". Ambang ditentukan dari data validasi.
- **Output:** 3 kemungkinan teratas beserta keyakinannya, ditambah tautan ke panduan penyakit terkait. Hasil disimpan ke riwayat progres.
- **Pembagian data (keputusan Claude, supaya angka evaluasi tidak bocor):**
  - **Model utama:** dilatih pada PlantVillage saja. Diuji pada data uji PlantVillage dan pada **split uji PlantDoc yang tidak pernah dipakai melatih**. Selisih keduanya dilaporkan sebagai penurunan akurasi dari foto lab ke foto nyata.
  - **Varian kedua (opsional):** dilatih pada PlantVillage ditambah split latih PlantDoc, lalu diuji pada split uji PlantDoc yang sama. Ini menunjukkan seberapa banyak foto lapangan membantu.

### 3.4 Master tanaman (asisten tanya-jawab dengan RAG)

- **Retrieval:** panduan tanaman dan panduan penyakit dipotong menjadi bagian-bagian kecil, diubah jadi embedding dengan model embedding multibahasa, lalu dicari yang paling relevan untuk setiap pertanyaan.
- **Konteks jawaban:** bagian panduan yang ditemukan, profil tanaman pengguna, beberapa entri progres terakhir, dan hasil cek foto terakhir.
- **Aturan jawaban (lewat system prompt):** jawab dalam bahasa Indonesia sederhana, sebutkan sumber, akui jika tidak tahu, jangan memberi dosis pestisida di luar sumber, dan sarankan ahli untuk kasus berat.
- **Dua "otak" yang bisa ditukar lewat satu pengaturan di server:**
  - **Lokal (default):** model terbuka kecil (kelas 3B–7B, misalnya Qwen 2.5) yang dijalankan lewat Ollama. Gratis, offline, dan data tidak keluar dari server.
  - **API (pembanding dan cadangan):** Gemini, dengan API key milik tim yang disimpan rahasia di server.
- **Bonus:** fine-tuning LoRA model lokal di Colab memakai dataset tanya-jawab tanaman yang disusun tim. Dikerjakan hanya jika inti sudah selesai.

### 3.5 Bonus: kualitas udara

Data ISPU historis Jakarta (Satu Data Jakarta/Kaggle) dipakai untuk ringkasan kategori per stasiun dan bulan. Jika waktu cukup, ditambah model prediksi kategori hari berikutnya yang dibandingkan dengan baseline. Hasilnya menjadi konteks di rekomendasi (misalnya catatan tanaman yang tahan lingkungan berdebu), **tanpa klaim tanaman membersihkan udara**.

## 4. Evaluasi (bahan Testing dan Results)

| Komponen | Cara uji | Metrik |
|---|---|---|
| Deteksi penyakit | Data uji terpisah; uji silang pada foto lapangan (PlantDoc) | Akurasi, F1 makro dan per kelas, confusion matrix, waktu inferensi per foto |
| Penolakan (ambang keyakinan) | Foto tanaman tidak didukung dan foto bukan daun | Tingkat penolakan yang benar, coverage vs akurasi |
| Pemahaman input rekomendasi | ±30 deskripsi pengguna dengan kriteria yang diharapkan | Akurasi per field hasil ekstraksi |
| Pemeringkatan rekomendasi | Skenario yang dilabeli relevansinya oleh tim (disebut evaluasi internal) | Precision@5 / NDCG, dibandingkan baseline sederhana |
| Master tanaman | Set uji ±50 pertanyaan dengan jawaban acuan | Ketepatan retrieval (hit@k); penilaian manual (benar, bersumber, aman); lokal vs API: kualitas, waktu respons, biaya |
| Efisiensi | Laptop demo (16 GB RAM) | Latensi per fitur, pemakaian memori |

Semua angka dan grafik dihasilkan oleh notebook atau skrip evaluasi yang bisa dijalankan ulang.

## 5. Teknologi

Python. Notebook Colab untuk training dan evaluasi. PyTorch untuk model gambar. Ollama untuk LLM lokal. Gemini API sebagai pembanding. SQLite untuk data Kebunku dan progres. Streamlit untuk aplikasi demo, dengan tampilan fungsional dulu dan dipercantik belakangan.

Aplikasi demo dijalankan di laptop tim dengan satu perintah. Deployment publik tidak termasuk.

**Model lokal saat demo (keputusan Claude):** sistem dirancang agar model kelas 3B tetap jalan dengan wajar di CPU dengan RAM 16 GB. Model 7B dipakai jika laptop punya GPU yang memadai. Jika saat demo jawaban lokal terlalu lambat, pengaturan dipindah ke API. Keduanya sudah diukur di evaluasi, jadi perpindahan ini tidak mengubah klaim laporan.

**Lingkup rencana kerja (keputusan Claude):** rencana kerja pertama mencakup aplikasi, data, training, evaluasi, dan bahan (angka, grafik, diagram, catatan lisensi). Penulisan proposal PKM, laporan evaluasi, slide, dan video dibuat sebagai rencana terpisah sesudahnya.

## 5a. Tim dan pembagian kerja

Proyek dikerjakan **satu orang**, dibantu Claude. Deadline longgar dan belum ditetapkan tanggalnya.

- **Claude:** menyusun draf seluruh data manual dari sumber resmi atau akademik, dengan sumber per bagian. Ini mencakup profil tanaman, panduan perawatan dan penyakit, set uji rekomendasi, set uji tanya-jawab, dan label relevansi. Claude juga menulis kode, notebook, dan skrip evaluasi.
- **Pemilik proyek:** memeriksa dan membetulkan draf data, menjalankan training di Colab (butuh akun Google), memasang Ollama di laptop, menyediakan API key Gemini, dan memberi label akhir pada penilaian manual.
- Karena penilai dan pembuat data adalah orang yang sama, semua penilaian manual disebut **evaluasi internal**.
- **Urutan kerja:** inti dulu (basis pengetahuan awal 20 tanaman → deteksi penyakit → master tanaman → rekomendasi → evaluasi), lalu katalog dilengkapi sampai 25–35. Bonus (ISPU, LoRA, varian model kedua) hanya dikerjakan setelah semua inti dan evaluasinya selesai.

## 6. Tujuan, bukan tujuan, dan anti-tujuan

**Tujuan:** tiga komponen AI (rekomendasi, deteksi penyakit, master tanaman) berjalan dalam satu alur demo, masing-masing dengan evaluasi terukur, serta bahan untuk semua bagian dokumen tugas.

**Bukan tujuan (untuk sekarang):** tampilan yang cantik, akun/login sungguhan, aplikasi HP, sensor atau IoT, fitur komunitas, karakter pet, deployment publik, dan melatih LLM dari nol.

**Anti-tujuan (gagal walaupun aplikasinya jalan):**
- AI memberi saran perawatan karangan yang tidak ada di sumber;
- diagnosis ditampilkan seolah pasti, atau tetap ditebak untuk tanaman yang tidak didukung model;
- angka evaluasi yang tidak bisa direproduksi atau dilebih-lebihkan;
- klaim "tanaman membersihkan polusi";
- pengguna harus mengurus API key atau hal teknis.

## 7. Batasan yang sudah diketahui

- Dataset penyakit kebanyakan tanaman pangan subtropis. Varietas lokal (misalnya cabai rawit) mungkin tidak terwakili dengan baik.
- Untuk tanaman hias belum ada deteksi penyakit. Dataset dicari bertahap.
- Model lokal kecil jawabannya lebih lemah daripada API, terutama dalam bahasa Indonesia.
- Relevansi rekomendasi dinilai oleh tim sendiri, jadi disebut evaluasi internal.
- Lisensi setiap dataset dan sumber teks harus diperiksa dan dicatat sebelum dipakai.

## 8. Pendekatan yang dipertimbangkan

| Pendekatan | Ringkasan | Keputusan |
|---|---|---|
| **A. Model sendiri + asisten RAG** (LLM lokal, API sebagai pembanding/cadangan) | Deteksi penyakit dilatih sendiri, rekomendasi dari basis pengetahuan kita, chat bersumber panduan kita | **Dipilih.** Bahan AI paling kuat dan terukur; privasi baik dengan model lokal |
| B. Semua model sendiri tanpa chat | Saran berupa templat per penyakit | Ditolak sebagai utama: "master tanaman" terasa kaku. Tetap dipakai sebagai cadangan jika LLM mati |
| C. Semua diserahkan ke LLM besar (foto langsung ke API) | Paling cepat dibuat | Ditolak: tidak ada yang dilatih atau diukur sendiri, bagian AI di laporan jadi lemah |

Pilihan "dua otak" (lokal default, API bisa ditukar) diputuskan bersama pengguna pada 15 Desember 2026.

## 9. Pemetaan ke bagian dokumen tugas

| Bagian tugas | Sumber isinya |
|---|---|
| Title, Objective, Use Case | Bagian 1–2 |
| AI Technologies, Technical Explanation | Bagian 3 dan 5 |
| Initial Design | Diagram alur (bagian 2) dan arsitektur (bagian 3) |
| Implementation | Aplikasi demo, notebook training, dan basis pengetahuan |
| Problem-Solving Approach | Bagian 2–3 |
| Testing, Results | Bagian 4 beserta grafik dari notebook evaluasi |
| Limitations | Bagian 7 dan temuan evaluasi |
| Ethics, Social Impact, Legal | Privasi (model lokal, data foto pengguna), bias dataset, risiko salah diagnosis, lisensi dataset/model, ketentuan layanan API, tanggung jawab atas saran |

## 10. Diserahkan ke pembuat

Arsitektur CNN dan hyperparameter, model embedding dan cara memotong teks, model LLM lokal yang tepat, bobot pemeringkatan, struktur folder kode, dan tata letak halaman Streamlit. Semuanya dipilih pembuat dengan syarat tetap memenuhi aturan dan metrik di atas, serta setiap pilihan dicatat beserta alasannya.
