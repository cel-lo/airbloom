"""Periksa data/plants.json dan data/guides. Keluar dengan kode 1 jika ada masalah."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from airbloom.catalog import check_data  # noqa: E402

data_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "data"
problems = check_data(data_dir)
for p in problems:
    print("-", p)
print(f"{len(problems)} masalah ditemukan." if problems else "Data bersih.")
sys.exit(1 if problems else 0)
