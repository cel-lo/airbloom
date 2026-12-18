# Diagram AirBloom (bahan bagian Initial Design dan Technical Explanation)

Diagram ditulis dalam Mermaid supaya bisa dibuat ulang dan ikut berubah bersama kode. GitHub dan VS Code menampilkannya langsung. Versi gambar untuk laporan ada di FigJam [AirBloom · Diagram](https://www.figma.com/board/FkUE0bQFGihGrH4idrUcLF) dan bisa diekspor ke PNG (pilih diagram → Export).

## 1. Arsitektur sistem

```mermaid
flowchart LR
  U([Pengguna awam]) --> UI

  subgraph UI[Aplikasi Streamlit]
    S[Saran Tanaman]
    K[Katalog]
    KB[Kebunku]
    CF[Cek Foto]
    TM[Tanya Master]
  end

  subgraph AI[Komponen AI · paket airbloom]
    REC[Rekomendasi hybrid<br/>baca cerita → filter → skor → alasan]
    DIS[Deteksi penyakit<br/>EfficientNet-B0 dilatih sendiri]
    RAG[Master tanaman<br/>pencarian e5 + LLM + penjaga]
  end

  subgraph DATA[Data dan model di server]
    PJ[(Katalog 31 tanaman<br/>plants.json + panduan bersumber)]
    DC[(21 kelas penyakit<br/>classes.json)]
    M1[(model.pt 16 MB)]
    IDX[(Indeks e5)]
    DB[(garden.db + foto<br/>data pengguna, lokal)]
  end

  subgraph LLM[Otak bahasa]
    GM[Gemini API<br/>utama bila key diisi, key di server]
    OL[Ollama · Qwen 2.5 7B<br/>lokal, cadangan]
  end

  S --> REC
  K --> PJ
  KB --> DB
  CF --> DIS
  TM --> RAG
  REC --> PJ
  DIS --> M1 & DC
  RAG --> IDX & PJ & DC & DB
  REC & RAG --> OL
  OL -. mati .-> GM
```

## 2. Alur pengguna

```mermaid
flowchart TD
  A[Buka AirBloom] --> B{Sudah tahu mau tanam apa?}
  B -- Belum --> C[Saran Tanaman:<br/>ceritakan kondisi atau isi formulir]
  C --> D[Maksimal 5 tanaman + alasan]
  B -- Sudah --> E[Jelajah Katalog per kelompok]
  D --> F[Tambah ke Kebunku]
  E --> F
  F --> G[Catat progres:<br/>siram, pupuk, foto, panen]
  G --> H{Ada masalah?}
  H -- Daun bercak --> I[Cek Foto]
  H -- Bingung merawat --> J[Tanya Master]
  I -- hasil ikut jadi konteks --> J
  I --> G
  J --> G
```

## 3. Saran Tanaman (rekomendasi hybrid)

```mermaid
flowchart TD
  T[Cerita bebas pengguna] --> X{Otak bahasa hidup?}
  X -- ya --> L[LLM mengubah cerita jadi kriteria JSON<br/>tempat, cahaya, waktu, tujuan, panas, cepat panen]
  X -- tidak / jawaban tak terbaca --> KW[Pembaca kata kunci]
  L --> V[Validasi skema:<br/>nilai tak sah dibuang, tidak ditebak]
  KW --> V
  V --> Q{Tempat dan cahaya jelas?}
  Q -- tidak --> ASK[Tanya balik ke pengguna]
  ASK --> V
  Q -- ya --> FL[Filter kelayakan:<br/>buang yang tidak cocok tempat/cahaya]
  FL --> SC[Skor berbobot:<br/>kesulitan 0,5 · panas 0,3 · panen 0,2]
  SC --> TOP[5 teratas + syarat yang membatasi]
  TOP --> R[Alasan: LLM atau templat]
  R --> G{Penjaga isi:<br/>klaim sesuai atribut?}
  G -- tidak --> TPL[Pakai alasan templat]
  G -- ya --> OUT[Tampilkan]
  TPL --> OUT
```

## 4. Cek Foto (deteksi penyakit daun)

```mermaid
flowchart LR
  subgraph Latih[Pelatihan · sekali, di laptop GPU]
    PV[(PlantVillage<br/>foto lab)] --> TR[Transfer learning<br/>EfficientNet-B0]
    TR --> MD[(model.pt)]
    PDc[(PlantDoc train<br/>foto lapangan)] --> TH[Pilih ambang keyakinan 0,75]
  end

  subgraph Pakai[Saat dipakai]
    P[Foto daun + tanaman dari Kebunku] --> S{Jenis tanaman<br/>didukung model?}
    S -- tidak --> NS[Belum bisa dicek otomatis,<br/>arahkan ke Tanya Master]
    S -- ya --> MK[Prediksi hanya di antara<br/>kelas milik tanaman itu]
    MK --> C{Keyakinan ≥ ambang?}
    C -- tidak --> UN[Belum yakin: foto ulang<br/>atau tanya ahli]
    C -- ya --> RES[3 kemungkinan teratas<br/>+ saran bersumber, tanpa dosis]
  end
  MD --> MK
  TH --> C
```

## 5. Tanya Master (RAG dengan penjaga)

```mermaid
flowchart TD
  Q[Pertanyaan + 3 tanya-jawab terakhir] --> D{Tanya dosis pestisida<br/>atau pupuk kimia?}
  D -- ya --> MD[Templat aman: tidak memberi dosis]
  D -- tidak --> P{Klaim tanaman<br/>membersihkan polusi?}
  P -- ya --> MP[Templat: tidak ada bukti di panduan]
  P -- tidak --> N[Tanaman dari pertanyaan, pilihan Kebunku,<br/>atau percakapan sebelumnya; boleh kosong]
  N --> R[Cari 4 potongan: panduan tanaman itu<br/>+ dasar berkebun, e5 multibahasa]
  R --> S{Skor ≥ ambang?}
  S -- ya --> PR[Prompt: potongan panduan + riwayat]
  S -- tidak --> PU[Prompt: tanpa potongan,<br/>boleh pengetahuan umum]
  PR --> LL{Gemini menjawab?<br/>tidak sibuk, kuota ada, < 20 s}
  PU --> LL
  LL -- ya --> A[Jawaban mengalir + nomor sumber]
  LL -- tidak --> OL{Ollama Qwen 7B hidup?}
  OL -- ya --> A
  OL -- tidak --> FB[Potongan panduan apa adanya,<br/>atau belum punya sumber]
  A --> T{Model menulis DI_LUAR_TOPIK?}
  T -- ya --> NO[Tolak: bukan pertanyaan tanaman]
  T -- tidak --> G{Takaran sekalimat dengan<br/>obat atau pupuk kimia?}
  G -- ya --> MD
  G -- tidak --> OK[Tampilkan + sumber;<br/>bagian tanpa sumber diberi tanda]
```
