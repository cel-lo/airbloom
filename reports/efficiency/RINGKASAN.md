# Ringkasan efisiensi

Dihasilkan otomatis oleh `scripts/eval_efficiency.py`. Laptop demo: RAM 16 GB, RTX 3050 Laptop 6 GB. Fitur Python diukur di cpu, masing-masing di prosesnya sendiri.

| Fitur | Waktu muat (s) | Satu panggilan, median (ms) | Memori puncak proses (MB) |
|---|---|---|---|
| Saran Tanaman (kata kunci + peringkat) | 0.02 | 0.07 | 29 |
| Cek Foto (EfficientNet-B0, CPU) | 4.17 | 16.54 | 632 |
| Tanya Master: pencarian panduan (e5-small) | 10.08 | 11.89 | 1597 |

Waktu muat termasuk impor pustaka dan panggilan pertama. Memori puncak termasuk Python dan pustakanya.

## Otak LLM (proses Ollama)

| Model | Memori terpakai (MB) | Di GPU |
|---|---|---|
| qwen2.5:7b | 4903 | 84% |

Waktu jawab otak ada di `reports/rag/RINGKASAN.md` dan `reports/rec/RINGKASAN.md`.
