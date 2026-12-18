# Sumber data tanaman

Diakses 16 Desember 2026 (11 tanaman tambahan Tahap 5: 17 Desember 2026). Isi `plants.json` dan `guides/` adalah **ringkasan dengan kata-kata sendiri**, bukan salinan. Setiap bagian panduan menyebut sumbernya.

| Kode | Sumber | Dipakai untuk | Catatan lisensi |
|---|---|---|---|
| JKT | BPTP Jakarta, Balitbangtan Kementan (2016). *Budidaya Sayuran di Pekarangan Sempit*, Seri Pertanian Perkotaan. Penulis Yudi Sastro. ISBN 978-979-3628-19-6. [PDF](https://repository.pertanian.go.id/bitstreams/9465c77c-c9db-4292-960e-f946c9aa037e/download) | Jenis sayuran untuk pot, ukuran media, media 1:1:1, penyiraman di pot 1–2 kali sehari, pupuk organik, kebutuhan matahari penuh, cara panen | Publikasi pemerintah di repositori Kementan. Dikutip sebagai rujukan dan diringkas, tidak disalin. |
| RIAU | BPTP Riau, Balitbangtan Kementan (2014). *Petunjuk Teknis Budidaya Sayuran Dataran Rendah*. Penyusun Suhendri Saputra, Sri Swastika. [PDF](https://repository.pertanian.go.id/bitstreams/58b20ed8-bf71-4893-94cb-fe8a131bde4c/download) | Umur panen, penyiraman, hama dan penyakit: bayam, sawi, kangkung, selada, pakcoy, daun bawang, seledri | Sama seperti di atas. Panduan ini untuk bedengan di lahan, bukan pot. |
| CABE | BPTP Jakarta, Balitbangtan Kementan (2016). *Budidaya Cabe di Perkotaan: Sebuah Panduan Teknis*. Ikrarwati dkk. ISBN 978-979-3628-29-5. [PDF](https://repository.pertanian.go.id/bitstreams/6e6468c8-818e-45c2-94be-717b93a88dc5/download) | Cabai dalam pot/polybag: ukuran pot, media, penyiraman, umur panen, hama dan penyakit | Sama seperti di atas. |
| NC | NC State Extension, *Plant Toolbox*, satu halaman per spesies di `plants.ces.ncsu.edu/plants/<nama-ilmiah>/` | Cahaya, ukuran dewasa, tingkat perawatan, toleransi panas, masalah umum, catatan racun | Situs universitas AS. Berlaku iklim Amerika Serikat; dipakai untuk atribut botani, bukan jadwal lokal. Diringkas, tidak disalin. |
| NCV | NC State Extension (2023). *Vegetable Gardening: A Beginner's Guide* (AG-12). [Halaman](https://content.ces.ncsu.edu/home-vegetable-gardening-a-quick-reference-guide) | `umum.md`: pot dan media, cahaya, cara menyiram, memupuk secukupnya, mulsa, mencegah hama tanpa obat | Publikasi universitas. Diringkas, tidak disalin. |
| IPM | UC IPM, *Pest Notes* (University of California): [Aphids](https://ipm.ucanr.edu/home-and-landscape/aphids/), [Whiteflies](https://ipm.ucanr.edu/home-and-landscape/whiteflies/), [Thrips](https://ipm.ucanr.edu/home-and-landscape/thrips/), [Spider Mites](https://ipm.ucanr.edu/home-and-landscape/spider-mites/) | `umum.md`: mengenali kutu daun, kutu kebul, thrips, tungau, dan cara mengatasinya tanpa obat | Publikasi universitas. Diringkas tanpa takaran obat apa pun. |

## Cara atribut diisi

- **water_interval_days = 1** untuk sayuran dan herba yang tercantum di JKT sebagai cocok untuk pot, berdasarkan anjuran penyiraman 1–2 kali sehari. Tanaman lain bernilai `null` karena sumbernya tidak menyebut jumlah hari.
- **difficulty** berasal dari tingkat perawatan di NC (Low → 1, Medium → 2, High → 3). Nilainya `null` jika halaman NC tidak ada (kangkung, sawi hijau, pakcoy, daun bawang).
- **heat_tolerance = high** hanya jika NC mencantumkan tahan panas. Selada `low` karena NC menyebut panas memicu berbunga dini. Selain itu `unknown`.
- **days_to_harvest** diambil dari RIAU/CABE (awal panen). Nilainya `null` jika tidak ada sumber. Angka panen dari NC (iklim AS, misalnya terong 105–133 hari) sengaja tidak dipakai.
- **mature_size_cm** untuk tanaman Tahap 5 = tinggi maksimum di NC, dibulatkan ke cm (monstera memakai tinggi di dalam ruangan).
- **lights:** Full sun → `tinggi`, Partial shade/Dappled → `sedang`, Deep shade/cahaya rendah → `rendah`. Sayuran mengikuti JKT, yang menyebut sayuran butuh matahari penuh.

## Keterbatasan yang perlu diperiksa pemilik proyek

1. **Kemangi**: nama ilmiahnya *Ocimum × africanum*, tetapi data botaninya diambil dari halaman NC untuk kerabatnya, *Ocimum basilicum* (basil). Hal ini ditulis jelas di judul sumber.
2. **Kentang dan stroberi**: hanya bersumber dari NC (iklim AS). Kecocokannya untuk dataran rendah Jakarta **belum diverifikasi** dan disebut di panduan.
3. **Nama ilmiah sawi hijau dan pakcoy** memakai nomenklatur umum (*B. rapa* var. *parachinensis* / subsp. *chinensis*). Sumber RIAU menulis keduanya *Brassica sinensis*.
4. **Dosis pestisida tidak dicantumkan** sama sekali, sesuai aturan desain. Pupuk kimia juga tidak diberi dosis.
5. Tanaman hias belum punya sumber Indonesia.
6. **Tanaman Tahap 5** (terong, kacang panjang, mentimun, kunyit, mint, lidah buaya, monstera, zamioculcas, bugenvil, puring, keladi hias):
   - Terong, kacang panjang, dan mentimun disebut JKT cocok untuk pot (sayuran buah, 1 tanaman per pot 3–10 kg; pot besar 2–3 tanaman untuk yang merambat). JKT juga menyebut terong cukup toleran kurang cahaya, jadi cahayanya `sedang`/`tinggi`.
   - RIAU tidak membahas ketiganya, jadi umur panennya `null`.
   - Kacang panjang memakai halaman NC *Vigna unguiculata* (tingkat spesies), karena halaman subspesiesnya 404.
   - Aglonema batal masuk karena halaman NC-nya 404.
   - Lidah buaya dimasukkan ke kelompok hias, bukan herba/bumbu, karena NC mencatat racun ringan bila termakan.

## Tambahan 18 Desember 2026 (Tanya Master)

- 27 panduan mendapat 2-4 bagian baru (cahaya dan tempat, perbanyakan, panen, hama dan penyakit, keamanan) dari halaman NC State Plant Toolbox yang sudah dipakai sebelumnya, dibaca ulang 18 Desember 2026. Hanya hal yang tertulis di halaman itu yang dipakai; suhu Fahrenheit, inci, dan galon diubah ke °C, cm, dan liter. Jadwal yang bergantung pada musim dingin AS (embun beku, zona) sengaja tidak dipakai.
- Kangkung, pakcoy, sawi hijau, dan daun bawang **belum** ditambah: halaman NC untuk tanaman itu tidak ada (404), dan halaman UF/IFAS serta UMN yang dicoba tidak bisa dibuka.
- `data/umum.md` (baru): dasar berkebun dari NCV dan IPM. Potongannya tidak terikat satu tanaman, jadi ikut dicari untuk semua pertanyaan.

