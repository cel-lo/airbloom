# Rencana 2 — Deteksi Penyakit Daun

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Model CNN yang kita latih sendiri untuk mengenali penyakit daun pada 5 tanaman katalog (cabai, tomat, kentang, jagung, stroberi), lengkap dengan evaluasi jujur (foto lab vs foto lapangan), penolakan saat tidak yakin, dan halaman "Cek Foto" yang menyimpan hasilnya ke riwayat Kebunku.

**Architecture:** Skrip `scripts/` menyiapkan data, melatih, dan mengevaluasi. Logika yang bisa diuji tanpa model asli ada di `airbloom/`: daftar kelas (`disease_classes.py`), pembagian data dan metrik (`disease_data.py`, `metrics.py`), serta inferensi dengan masking per jenis tanaman dan ambang penolakan (`disease.py`). Bobot model disimpan di `models/disease/` (tidak masuk git). Metadata model (urutan kelas, ambang) dan hasil evaluasi (`reports/disease/`) masuk git.

**Tech Stack:** PyTorch + torchvision (wheel CUDA 12.8 untuk training di RTX 3050; inferensi di aplikasi cukup CPU), `datasets` (Hugging Face) untuk mengunduh PlantVillage, numpy, matplotlib untuk grafik. Tanpa scikit-learn: metrik dihitung sendiri dengan numpy, diuji.

**Spec:** `docs/design/2026-12-15-airbloom-ai-design.md` (bagian 3.3, 4, 7, 10)

## Keputusan pembuat (bagian 10 desain menyerahkan ini ke pembuat)

- **Training di laptop sendiri (RTX 3050 6 GB), bukan Colab.** Skripnya biasa (bukan notebook), jadi bisa dijalankan juga di Colab jika laptop terlalu lambat.
- **Sumber PlantVillage: Hugging Face `mohanty/PlantVillage`, konfigurasi `color`** (CC BY-SA 3.0). Pembagian train/test dari sana sudah dipisah per daun (`leaf_id`), jadi tidak bocor. Versi Mendeley ditolak karena sudah diaugmentasi: salinan augmentasi bisa jatuh di data latih dan data uji sekaligus, sehingga angka evaluasi jadi terlalu bagus.
- **Sumber PlantDoc: GitHub `pratikkayal/PlantDoc-Dataset`** (CC BY 4.0). Split `train` PlantDoc **tidak dipakai melatih**. Split ini hanya dipakai untuk menentukan ambang penolakan (kalibrasi). Split `test` PlantDoc menjadi uji lapangan yang tidak pernah disentuh.
- **Arsitektur:** EfficientNet-B0 pra-latih ImageNet dari torchvision, input 224 px. Training 2 fase: kepala saja 2 epoch dengan lr 1e-3, lalu seluruh jaringan maksimal 8 epoch dengan lr 3e-4, AdamW, cosine. Mixed precision, batch 32, seed 42. Model terbaik dipilih dari F1 makro di validasi PV.
- **Ambang penolakan:** dipilih di set kalibrasi PlantDoc. Ambang adalah nilai `t` yang memaksimalkan (jumlah jawaban benar yang diterima − jumlah jawaban salah yang diterima). Artinya, model hanya menjawab jika jawabannya lebih mungkin benar daripada salah.
- **Uji "bukan tanaman yang didukung" (OOD):** daun tanaman lain dari data uji PV (apel, anggur, dan lain-lain) dan dari PlantDoc test. Setiap foto diperiksa seolah-olah pengguna memilih tomat. Yang diukur adalah persentase foto yang ditolak.

## Global Constraints

- Semua teks yang terlihat pengguna dalam bahasa Indonesia sederhana, tanpa istilah "model", "confidence", atau "softmax". Keyakinan ditampilkan sebagai persen.
- Hasil cek foto **bukan diagnosis pasti**. Halaman selalu menampilkan: "Ini perkiraan dari foto, bukan diagnosis pasti."
- Tidak ada dosis pestisida. Tindakan yang disarankan hanya tindakan budidaya (buang daun sakit, jarak tanam, sanitasi, tanya penyuluh), masing-masing bersumber.
- Kelas penyakit dibatasi pada tanaman yang ada di katalog dan bertanda `supported_by_disease_model: true`.
- Tidak ada kebocoran data: PlantDoc test tidak dipakai untuk memilih apa pun (model, epoch, ambang).
- Gambar dataset (`data/raw/`) dan bobot model (`models/`) tidak masuk git.
- Unduhan besar (torch ±3 GB, PlantVillage, PlantDoc, bobot ImageNet) hanya dijalankan setelah pemilik setuju.
- Semua angka di `reports/disease/` dihasilkan ulang oleh `scripts/eval_disease.py`, tidak diketik tangan.

## Review Focus

1. **File model belum ada** (aplikasi baru di-clone, belum training). Halaman Cek Foto harus menampilkan pesan "Fitur cek foto belum siap", bukan crash. Diuji di Task 6 (`test_cek_foto_without_model_shows_message`).
2. **Urutan kelas di metadata model tidak cocok dengan `classes.json`** (misalnya kelas diubah sesudah training). Pemuat model harus menolak dengan pesan jelas, bukan diam-diam salah label. Diuji di Task 4 (`test_load_rejects_class_mismatch`).
3. **Foto PNG RGBA, grayscale, sangat kecil, atau orientasi EXIF.** Harus tetap bisa diprediksi tanpa error. Diuji di Task 4 (`test_preprocess_handles_rgba_gray_tiny`).
4. **Tanaman tidak didukung** (misalnya selada). Hasilnya status `unsupported` tanpa menjalankan model, dan halaman mengarahkan pengguna ke master tanaman. Diuji di Task 4 (`test_diagnose_unsupported_plant`).
5. **Gambar duplikat antara PlantDoc train dan test.** Duplikat dibuang dari set kalibrasi supaya tidak bocor ke uji lapangan. Diuji di Task 1 (`test_drop_duplicates_removes_calib_copies_of_test`).

---

### Task 1: Dependensi, daftar kelas, dan penyiapan data

**Files:**
- Create: `requirements-train.txt` (`datasets`, `matplotlib`, `numpy`). Tambahkan `torch` dan `torchvision` ke `requirements.txt`. Instruksi pasang wheel CUDA ditulis di README.
- Create: `data/disease/classes.json`, `airbloom/disease_classes.py`, `airbloom/disease_data.py`, `scripts/prepare_disease_data.py`
- Modify: `.gitignore` (tambah `data/raw/`, `models/**/*.pt`), `airbloom/catalog.py` (`check_data` ikut memeriksa `classes.json`)
- Test: `tests/test_disease_classes.py`, `tests/test_disease_data.py`

**Interfaces:**
- Produces:
  - `DiseaseClass(id: str, plant_id: str, name: str, healthy: bool, pv_label: str, plantdoc_folder: str | None, summary: str, actions: tuple[str, ...], sources: tuple[Source, ...])` (frozen dataclass; `Source` dari `airbloom.kb`).
  - `load_classes(data_dir: Path) -> list[DiseaseClass]` dengan urutan stabil (urut `id`). `validate_classes(raw: list, catalog: Catalog) -> list[str]` mengembalikan pesan Indonesia.
  - `leaf_split(rows: list[tuple[str, str]], val_frac: float, seed: int) -> tuple[set[str], set[str]]`. Input berupa `(leaf_id, label)`, output berupa himpunan `leaf_id` train dan val. Satu daun tidak pernah ada di dua sisi. Pembagian dilakukan per label.
  - `drop_duplicates(calib: list[Path], test: list[Path]) -> list[Path]`: membuang file kalibrasi yang md5-nya sama dengan file test.
  - Tata letak data: `data/raw/disease/{pv_train,pv_val,pv_test,pd_calib,pd_test}/<class_id>/*.jpg` dan `data/raw/disease/{ood_pv,ood_pd}/*.jpg`.

**21 kelas** (`id` → `pv_label` → folder PlantDoc):

| id | tanaman | pv_label | PlantDoc |
|---|---|---|---|
| cabai-sehat | cabai | Pepper,_bell___healthy | Bell_pepper leaf |
| cabai-bercak-bakteri | cabai | Pepper,_bell___Bacterial_spot | Bell_pepper leaf spot |
| jagung-sehat | jagung | Corn_(maize)___healthy | — |
| jagung-bercak-daun-abu | jagung | Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot | Corn Gray leaf spot |
| jagung-karat | jagung | Corn_(maize)___Common_rust_ | Corn rust leaf |
| jagung-hawar-daun | jagung | Corn_(maize)___Northern_Leaf_Blight | Corn leaf blight |
| kentang-sehat | kentang | Potato___healthy | — |
| kentang-bercak-kering | kentang | Potato___Early_blight | Potato leaf early blight |
| kentang-busuk-daun | kentang | Potato___Late_blight | Potato leaf late blight |
| stroberi-sehat | stroberi | Strawberry___healthy | Strawberry leaf |
| stroberi-hangus-daun | stroberi | Strawberry___Leaf_scorch | — |
| tomat-sehat | tomat | Tomato___healthy | Tomato leaf |
| tomat-bercak-bakteri | tomat | Tomato___Bacterial_spot | Tomato leaf bacterial spot |
| tomat-bercak-kering | tomat | Tomato___Early_blight | Tomato Early blight leaf |
| tomat-busuk-daun | tomat | Tomato___Late_blight | Tomato leaf late blight |
| tomat-jamur-daun | tomat | Tomato___Leaf_Mold | Tomato mold leaf |
| tomat-bercak-septoria | tomat | Tomato___Septoria_leaf_spot | Tomato Septoria leaf spot |
| tomat-tungau | tomat | Tomato___Spider_mites Two-spotted_spider_mite | — |
| tomat-bercak-target | tomat | Tomato___Target_Spot | — |
| tomat-keriting-kuning | tomat | Tomato___Tomato_Yellow_Leaf_Curl_Virus | Tomato leaf yellow virus |
| tomat-mosaik | tomat | Tomato___Tomato_mosaic_virus | Tomato leaf mosaic virus |

Nama label di Hugging Face mungkin ditulis berbeda (misalnya lewat field `crop`/`disease`). Jika begitu, cocokkan secara manual dan catat sebagai Ruling. `summary`, `actions`, dan `sources` ditulis Claude dari sumber penyuluhan (NC State Extension, Kementan/BPTP, university extension lain) dan diperiksa pemilik. Sumber cabai (*C. annuum*) dipakai untuk paprika PlantVillage, dan batasan ini dicatat.

- [ ] **Step 1: Tulis tes gagal** di `tests/test_disease_classes.py`:
  - `test_real_classes_valid`: `validate_classes` pada data asli menghasilkan `[]`; ada 21 kelas; setiap `plant_id` bertanda `supported_by_disease_model`.
  - `test_unknown_plant_rejected`: kelas dengan plant_id `"selada"` (tidak didukung) atau `"anggrek"` (tidak ada) menghasilkan pesan yang menyebut id-nya.
  - `test_duplicate_ids_and_pv_labels_rejected`.
  - `test_each_supported_plant_has_healthy_class`.
  - `test_check_data_reports_bad_classes`: `classes.json` fixture yang rusak muncul di `check_data`.
- [ ] **Step 2:** `.venv\Scripts\python -m pytest tests/test_disease_classes.py -q`. Expected: FAIL (modul belum ada).
- [ ] **Step 3:** Implementasikan `disease_classes.py`, `classes.json`, dan sambungan ke `check_data`. Fixture `tests/fixtures/` ditambah `disease/classes.json` berisi 2 kelas untuk `cabai-rawit`, dan fixture tanamannya diberi `supported_by_disease_model: true`.
- [ ] **Step 4:** Tes di Step 2 lulus. Seluruh suite tetap hijau. `scripts/check_data.py` mencetak "Data bersih."
- [ ] **Step 5: Tulis tes gagal** di `tests/test_disease_data.py`:
  - `test_leaf_split_no_leaf_on_both_sides`: 100 baris dengan 40 leaf_id (beberapa daun punya 3 foto); irisan train∩val kosong; gabungannya = semua leaf_id.
  - `test_leaf_split_fraction_per_label`: dua label masing-masing 50 daun, `val_frac=0.2`, menghasilkan 10±1 daun val per label.
  - `test_leaf_split_deterministic`: seed sama → hasil sama.
  - `test_drop_duplicates_removes_calib_copies_of_test`: file kalibrasi yang isinya sama byte-per-byte dengan file test dibuang, yang lain tetap.
- [ ] **Step 6:** Jalankan, Expected: FAIL. Implementasikan `disease_data.py`. Jalankan lagi, Expected: PASS.
- [ ] **Step 7:** Tulis `scripts/prepare_disease_data.py`:
  - Unduh PV `color` lewat `datasets.load_dataset("mohanty/PlantVillage", "color")`.
  - Kelas kita: train dibagi dengan `leaf_split(val_frac=0.15, seed=42)` menjadi `pv_train`/`pv_val`, test masuk `pv_test`.
  - Kelas tanaman lain dari test PV: ambil maksimal 1500 foto acak (seed 42) ke `ood_pv`.
  - Unduh zip PlantDoc dari `https://codeload.github.com/pratikkayal/PlantDoc-Dataset/zip/refs/heads/master` ke `data/raw/` dan ekstrak ke folder kosong baru.
  - Folder yang dipetakan: `train` ke `pd_calib` (setelah `drop_duplicates`), `test` ke `pd_test`. Folder test yang tidak dipetakan masuk `ood_pd`.
  - Skrip idempoten: folder yang sudah ada dilewati.
  - Di akhir, skrip mencetak tabel jumlah foto per split per kelas dan menyimpannya ke `reports/disease/data_counts.csv`.
- [ ] **Step 8: (perlu persetujuan unduhan dari pemilik)**
  - Pasang torch:
    ```powershell
    .venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
    ```
  - Pasang kebutuhan training:
    ```powershell
    .venv\Scripts\python -m pip install -r requirements-train.txt
    ```
  - Siapkan data:
    ```powershell
    .venv\Scripts\python scripts\prepare_disease_data.py
    ```
  - Expected: `torch.cuda.is_available()` → True. `data_counts.csv` berisi 21 kelas dengan pv_train > 0 untuk semua kelas, dan pd_test > 0 untuk 16 kelas yang punya padanan PlantDoc.
- [ ] **Step 9: Commit** (kode, `classes.json`, `data_counts.csv`, tes; tanpa `data/raw/`).

### Task 2: Metrik evaluasi

**Files:** Create `airbloom/metrics.py`. Test: `tests/test_metrics.py`

**Interfaces:**
- Produces (semua menerima `np.ndarray` label int):
  - `confusion(y_true, y_pred, n: int) -> np.ndarray` (baris = benar, kolom = prediksi)
  - `per_class_prf(cm) -> list[tuple[float, float, float]]`
  - `macro_f1(cm, labels: list[int] | None = None) -> float`. Jika `labels` diberikan, hanya kelas itu yang dirata-rata. Ini dipakai untuk PlantDoc yang hanya punya 16 kelas.
  - `accuracy(cm) -> float`
  - `coverage_curve(conf: np.ndarray, correct: np.ndarray, thresholds) -> list[tuple[float, float, float]]` yang mengembalikan `(t, coverage, accuracy_on_accepted)`.
  - `choose_threshold(conf, correct, thresholds) -> float`: argmax dari (benar diterima − salah diterima). Jika seri, pilih `t` terkecil.

- [ ] **Step 1: Tes gagal:**
  - `test_confusion_and_accuracy_small_example` (hitungan manual 3 kelas)
  - `test_macro_f1_zero_division_is_zero` (kelas tanpa prediksi → F1 0, tanpa warning)
  - `test_macro_f1_subset_labels`
  - `test_coverage_curve_monotonic_coverage`
  - `test_choose_threshold_prefers_net_correct`: conf=[.9,.8,.6,.4], correct=[1,1,0,0], thresholds=[0,.5,.7] → 0.7. Dengan correct=[1,1,1,0] → 0.5.
- [ ] **Step 2:** Jalankan, Expected: FAIL. **Step 3:** Implementasi. **Step 4:** Expected: PASS, suite hijau.
- [ ] **Step 5: Commit.**

### Task 3: Training

**Files:** Create `airbloom/vision.py`, `scripts/train_disease.py`. Test: `tests/test_vision.py`

**Interfaces:**
- Produces:
  - `build_model(n_classes: int, pretrained: bool) -> torch.nn.Module` (EfficientNet-B0 dengan kepala `n_classes`)
  - `eval_transform() -> Callable[[PIL.Image], Tensor]` (resize 256, center crop 224, normalisasi ImageNet). Dipakai sama persis oleh training, evaluasi, dan aplikasi.
  - `train_transform()`: RandomResizedCrop 224 (scale 0.6–1), flip horizontal, rotasi ±20°, ColorJitter 0.3/0.3/0.3. ColorJitter membantu menghadapi foto lapangan.
  - Keluaran training: `models/disease/model.pt` (state_dict) dan `models/disease/meta.json` = `{"arch": "efficientnet_b0", "classes": [id...], "img_size": 224, "threshold": null, "trained_on": "plantvillage-color", "epochs_run": int, "val_macro_f1": float, "created": iso}`. Salinan `meta.json` disimpan ke `reports/disease/model_meta.json` (masuk git).
  - Log per epoch: `reports/disease/train_log.csv` (epoch, phase, train_loss, val_loss, val_acc, val_macro_f1, seconds).

- [ ] **Step 1: Tes gagal** (CPU, `pretrained=False`, cepat):
  - `test_build_model_output_shape`: input (2,3,224,224) → output (2,21).
  - `test_eval_transform_shape_and_deterministic`.
  - `test_train_smoke`: membuat folder sintetis 2 kelas × 4 gambar 64px di `tmp_path`, menjalankan `scripts/train_disease.py --data <tmp> --out <tmp>/m --epochs-head 1 --epochs-full 1 --no-pretrained --device cpu --batch 4`, lalu memeriksa bahwa `model.pt`, `meta.json` (classes = 2 nama folder, urut), dan `train_log.csv` ada. Skrip menerima argumen `--classes-from-folders` khusus untuk tes ini. Tanpa argumen itu, urutan kelas diambil dari `load_classes`.
- [ ] **Step 2:** Jalankan, Expected: FAIL. **Step 3:** Implementasi (ImageFolder; early stopping patience 3 berdasarkan val macro-F1; `torch.backends.cudnn.benchmark`; `num_workers=2` dengan `if __name__ == "__main__"` karena berjalan di Windows). **Step 4:** Expected: PASS.
- [ ] **Step 5: Training sungguhan:**
  ```powershell
  .venv\Scripts\python scripts\train_disease.py --data data\raw\disease --out models\disease
  ```
  Jalankan di latar belakang dan catat durasinya. Expected: val macro-F1 ≥ 0.95. Angka PV memang biasanya sangat tinggi, dan inilah alasan uji PlantDoc dibutuhkan. Jika satu epoch lebih dari 20 menit, buat Ruling: turunkan ke MobileNetV3-Large atau pindah ke Colab.
- [ ] **Step 6: Commit** (kode, tes, `train_log.csv`, `model_meta.json`; tanpa `.pt`).

### Task 4: Modul inferensi (masking, penolakan)

**Files:** Create `airbloom/disease.py`. Test: `tests/test_disease.py`

**Interfaces:**
- Consumes: `load_classes`, `build_model`, `eval_transform`.
- Produces:
  - `Diagnosis(status: Literal["ok","uncertain","unsupported"], top: tuple[tuple[DiseaseClass, float], ...], message: str)` (frozen). `top` berisi maksimal 3 kelas milik tanaman itu, dengan probabilitas yang sudah dinormalisasi ulang di antara kelas tanaman itu. Untuk status `unsupported`, `top` kosong.
  - `masked_probs(logits: np.ndarray, allowed: list[int]) -> np.ndarray` (softmax hanya atas indeks `allowed`, nol di luar).
  - `class DiseaseModel` dengan:
    - `load(model_dir: Path, classes: list[DiseaseClass]) -> DiseaseModel`, yang melempar `ModelNotReady` jika file tidak ada dan `ValueError` jika urutan kelas di meta ≠ `classes`.
    - `.logits(img: PIL.Image) -> np.ndarray`
    - `.diagnose(img, plant_id) -> Diagnosis`
    - `.threshold`, yang diambil dari meta. Jika `null`, nilainya 0.5.
  - Pesan:
    - unsupported: "Jenis tanaman ini belum bisa dicek otomatis. Tanyakan ke master tanaman."
    - uncertain: "Belum yakin dari foto ini. Coba foto ulang daun yang bergejala dari dekat dengan cahaya terang, atau tanyakan ke penyuluh."
    - ok sehat: "Daun tampak sehat."
    - ok sakit: "Kemungkinan besar: <nama>."
- Gambar diproses dengan `ImageOps.exif_transpose` lalu `.convert("RGB")` sebelum `eval_transform`.

- [ ] **Step 1: Tes gagal** (memakai model kecil buatan tes: `build_model(n, pretrained=False)` yang disimpan ke `tmp_path` beserta meta. Jika diperlukan, logits dipalsukan dengan subclass yang meng-override `.logits`):
  - `test_masked_probs_sum_to_one_and_zero_outside`
  - `test_diagnose_unsupported_plant`
  - `test_diagnose_ok_top3_only_from_plant` (logits palsu memberi skor tertinggi ke kelas tomat, padahal plant_id cabai → yang dikembalikan hanya kelas cabai, dan cabai hanya punya 2 kelas)
  - `test_diagnose_uncertain_below_threshold`
  - `test_load_rejects_class_mismatch`
  - `test_load_missing_files_raises_model_not_ready`
  - `test_preprocess_handles_rgba_gray_tiny` (RGBA 300px, L 300px, RGB 10px → `.logits` berbentuk (n,))
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS, suite hijau.
- [ ] **Step 5: Commit.**

### Task 5: Evaluasi dan grafik

**Files:** Create `scripts/eval_disease.py`. Output ke `reports/disease/`. Test: `tests/test_eval_disease.py`

**Interfaces:**
- Consumes: `DiseaseModel`, `metrics.*`, tata letak data dari Task 1.
- Langkah skrip:
  1. Prediksi `pd_calib` dengan masking sesuai tanaman label → `choose_threshold`, thresholds 0.00–0.99 langkah 0.01. Ambang ditulis ke `models/disease/meta.json` dan `reports/disease/model_meta.json`.
  2. Evaluasi `pv_test` dan `pd_test`. Setiap set dievaluasi dua kali: tanpa masking (21 kelas) dan dengan masking per tanaman. Dihitung akurasi, macro-F1 (PD: hanya 16 kelas yang ada), F1 per kelas, dan confusion matrix.
  3. Penolakan:
     - Coverage dan akurasi di ambang terpilih untuk `pd_test`.
     - OOD: `ood_pv` dan `ood_pd` diprediksi seolah tanaman "tomat", lalu dihitung persentase yang ditolak (status uncertain).
     - Selain itu, setiap foto di `pd_test` diprediksi dengan plant_id yang salah (diputar ke tanaman berikutnya) untuk melihat apakah model "menebak dengan yakin" pada tanaman yang salah.
  4. Latensi: median dan p95 waktu `diagnose` per foto di CPU (100 foto, setelah 5 kali pemanasan). Ukuran file model dalam MB.
- Output:
  - `metrics.json`
  - `per_class.csv`
  - `confusion_pv.png`, `confusion_pd.png` (dinormalisasi per baris, label `id`)
  - `coverage_pd.png` (coverage vs akurasi, dengan garis di ambang terpilih)
  - `pv_vs_pd.png` (batang: akurasi dan macro-F1 PV vs PD, dengan dan tanpa masking)
  - `RINGKASAN.md`: tabel angka dari `metrics.json` dan 5 contoh gagal PD (nama file, label benar, prediksi). Dihasilkan otomatis.
- Grafik mengikuti skill `dataviz` (baca sebelum menulis kode grafik).

- [ ] **Step 1: Tes gagal** `test_eval_end_to_end_tiny`: data sintetis mini dengan semua split dan model kecil acak (pakai helper dari Task 4) → skrip dengan `--model-dir --data --out --device cpu --latency-n 3` menghasilkan semua file output. `metrics.json` punya kunci `pv_test`, `pd_test`, `threshold`, `ood`, `latency_ms`, dan nilai ambang di meta tidak lagi null.
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS.
- [ ] **Step 5: Evaluasi sungguhan:**
  ```powershell
  .venv\Scripts\python scripts\eval_disease.py
  ```
  Baca `RINGKASAN.md`. Penurunan dari PV ke PD **diharapkan besar** (literatur PlantDoc melaporkan penurunan tajam). Angka apa pun dilaporkan apa adanya, tidak "diperbaiki" dengan memakai pd_test.
- [ ] **Step 6: Commit** (skrip, tes, seluruh `reports/disease/`).

### Task 6: Halaman Cek Foto + simpan ke riwayat

**Files:**
- Create `app/pages/3_Cek_Foto.py`
- Modify `airbloom/garden.py` (`ENTRY_KINDS` + `"cek_foto": "Cek foto"`), `app/state.py` (`get_disease_model()` dengan cache; env `AIRBLOOM_MODEL_DIR`, default `models/disease`), `app/Home.py` (tautan halaman)
- Test: `tests/test_app.py` (tambahan)

**Perilaku:**
- Pilih tanaman dari Kebunku. Jika Kebunku kosong: "Tambahkan tanaman ke Kebunku dulu."
- Jika jenis tanaman tidak didukung, pesan unsupported langsung tampil sebelum upload.
- Upload foto (jpg/png), lalu tombol "Cek".
- Hasil:
  - Status `ok`: maksimal 3 kemungkinan beserta persennya. Untuk kemungkinan teratas, tampilkan juga `summary`, `actions`, dan sumber (tautan).
  - Status `uncertain`: pesannya saja, ditambah 3 kemungkinan dalam expander "Lihat perkiraan".
  - Kalimat "Ini perkiraan dari foto, bukan diagnosis pasti." selalu tampil.
- Tombol "Simpan ke riwayat" menambah entry `cek_foto` dengan foto tersebut. Catatannya berisi teks ringkas, misalnya "Cek foto: kemungkinan Bercak kering (82%)" atau "Cek foto: belum yakin".
- `ModelNotReady` → pesan "Fitur cek foto belum siap di komputer ini." tanpa crash.

- [ ] **Step 1: Tes gagal:**
  - `test_cek_foto_without_model_shows_message` (`AIRBLOOM_MODEL_DIR` ke folder kosong)
  - `test_cek_foto_empty_garden_message`
  - `test_cek_foto_unsupported_plant_message` (fixture selada)
  - `test_garden_accepts_cek_foto_kind`
- [ ] **Step 2:** FAIL. **Step 3:** Implementasi. **Step 4:** PASS, suite hijau.
- [ ] **Step 5: Cek manual di browser** dengan model asli: tambahkan tomat ke Kebunku, cek 1 foto dari `pd_test` dan 1 foto dari `ood_pd`, simpan ke riwayat, dan pastikan tampil di Kebunku. Ambil screenshot ke `docs/screenshots/rencana-2/`. Upload tidak bisa dilakukan lewat browser bawaan. Jika begitu, catat sebagai Ruling dan andalkan AppTest + `diagnose` pada foto asli lewat skrip kecil.
- [ ] **Step 6: Commit.**

### Task 7: Lisensi, README, dan peta tahapan

**Files:** Create `data/disease/LISENSI.md`. Modify `README.md`, `docs/superpowers/plans/2026-12-16-00-peta-tahapan.md`.

- [ ] **Step 1:** `LISENSI.md` berisi:
  - PlantVillage: CC BY-SA 3.0. Kutip Hughes & Salathé 2015 (arXiv:1511.08060) dan sebutkan sumber Hugging Face.
  - PlantDoc: CC BY 4.0. Kutip Singh dkk. 2020 (CoDS-COMAD).
  - Catatan ShareAlike: gambar tidak didistribusikan ulang. Bobot model dibagikan hanya di zip tugas dengan atribusi yang sama.
  - Bobot ImageNet torchvision (BSD-3 untuk kode, dan catatan lisensi ImageNet untuk penelitian).
  - Batasan: paprika dipakai sebagai wakil cabai; data PV berupa foto lab; PlantDoc test kecil per kelas.
- [ ] **Step 2:** README memuat cara memasang torch CUDA/CPU, menyiapkan data, training, evaluasi, dan memakai Cek Foto.
- [ ] **Step 3:** Peta tahapan: baris 2 menjadi "Selesai" dengan tautan ke rencana ini dan ke `reports/disease/RINGKASAN.md`.
- [ ] **Step 4:** Suite penuh lulus dan `check_data` bersih. **Commit.**

---

## Catatan pelaksanaan (keputusan yang menyimpang dari rencana)

- **Data disimpan di `D:\airbloom-data`** (permintaan pemilik). Semua skrip menerima `--root`/`--data`, atau membaca env `AIRBLOOM_RAW_DIR`.
- **PlantVillage tidak diunduh lewat library `datasets`.** Dataset di Hugging Face berupa skrip pemuat, dan versi baru `datasets` tidak lagi menjalankan skrip pemuat. Sebagai gantinya, skrip membaca `data.zip` (2,18 GB) dan file split resminya langsung. `leaf_id` dihitung dengan aturan yang sama dengan `plant_village.py` resmi, lewat `pv_leaf_id` yang sudah diuji. `datasets` tidak dicantumkan di `requirements-train.txt`.
- **Kebocoran di split resmi PlantVillage:** 237 foto uji ternyata salinan ("X copy") dari foto yang ada di data latih. Semuanya dari kelas jagung dan tomat. Foto-foto ini dibuang dari `pv_test`, dan jumlahnya dicatat di `data_counts.csv` (`pv_test_leak_removed`).
- **Nama file PlantDoc** ada yang berisi `?`, yang tidak valid di Windows. Nama file dibersihkan saat disalin.
- **`classes.json` opsional di `check_data`:** katalog tanpa model penyakit tetap sah. `validate_classes` menerima data tanaman mentah (`dict` id → tanaman), bukan objek `Catalog`.
- **Kebunku:** jenis catatan `cek_foto` disembunyikan dari formulir manual dan hanya dibuat oleh halaman Cek Foto. `_to_jpeg` diganti nama menjadi `normalize_photo` karena dipakai ulang oleh Cek Foto.
