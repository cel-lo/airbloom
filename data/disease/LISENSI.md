# Lisensi dan atribusi data deteksi penyakit daun

| Bahan | Sumber | Lisensi | Dipakai untuk |
|---|---|---|---|
| PlantVillage (konfigurasi `color`) | [Hugging Face mohanty/PlantVillage](https://huggingface.co/datasets/mohanty/PlantVillage), asal: [spMohanty/PlantVillage-Dataset](https://github.com/spMohanty/PlantVillage-Dataset) | CC BY-SA 3.0 | Melatih model (train/val) dan uji foto lab (test) |
| PlantDoc | [GitHub pratikkayal/PlantDoc-Dataset](https://github.com/pratikkayal/PlantDoc-Dataset) | CC BY 4.0 | Split `train`: 75% (`pd_train`) ikut melatih model aplikasi, 25% (`pd_cal`) memilih epoch dan ambang. Split `test`: hanya uji foto lapangan, tidak pernah dipakai melatih atau memilih. |
| Bobot awal EfficientNet-B0 (ImageNet) | [torchvision](https://pytorch.org/vision/stable/models/generated/torchvision.models.efficientnet_b0.html) | Kode BSD-3; bobot dilatih pada ImageNet (syarat pemakaian ImageNet untuk riset/non-komersial) | Titik awal transfer learning |
| Penjelasan dan tindakan per penyakit (`classes.json`) | NC State Extension, University of Minnesota Extension, UC IPM, UF/IFAS EDIS (tautan per kelas) | Dikutip dan diringkas dengan atribusi | Teks di halaman Cek Foto |

## Kutipan

- Hughes, D. P., & Salathé, M. (2015). *An open access repository of images on plant health to enable the development of mobile disease diagnostics.* arXiv:1511.08060.
- Mohanty, S. P., Hughes, D. P., & Salathé, M. (2016). Using deep learning for image-based plant disease detection. *Frontiers in Plant Science*, 7, 1419. https://doi.org/10.3389/fpls.2016.01419
- Singh, D., Jain, N., Jain, P., Kayal, P., Kumawat, S., & Batra, N. (2020). PlantDoc: A dataset for visual plant disease detection. *Proceedings of the 7th ACM IKDD CoDS and 25th COMAD*, 249–253. https://doi.org/10.1145/3371158.3371196

## Catatan

- Gambar dataset tidak didistribusikan ulang dan tidak masuk git. Skrip `scripts/prepare_disease_data.py` mengunduhnya dari sumber aslinya.
- CC BY-SA 3.0 mensyaratkan karya turunan dibagikan dengan lisensi yang sama. Bobot model dilatih dari PlantVillage dan sebagian PlantDoc (CC BY 4.0, cukup atribusi), jadi dibagikan di berkas tugas dengan atribusi keduanya dan lisensi CC BY-SA 3.0.
- Tidak ada dosis pestisida di teks aplikasi. Tindakan yang ditulis hanya tindakan budidaya.

## Batasan yang perlu disebut di laporan

- PlantVillage memakai paprika (*Capsicum annuum*, "Pepper, bell") sebagai wakil cabai. Cabai keriting dan cabai rawit belum terwakili.
- Foto PlantVillage berlatar seragam di lab. Inilah alasan ada uji PlantDoc.
- PlantDoc test kecil (puluhan foto per kelas atau kurang), jadi angka per kelasnya kasar. Lima kelas tidak punya padanan PlantDoc sama sekali: jagung sehat, kentang sehat, stroberi hangus daun, tomat tungau, dan tomat bercak target.
- Sumber penjelasan penyakit berasal dari penyuluhan Amerika Serikat. Kondisi Jakarta (dataran rendah, tropis) bisa berbeda, jadi untuk kasus serius pengguna diarahkan ke penyuluh.
