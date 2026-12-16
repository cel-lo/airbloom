"""Kebunku: tanaman milik pengguna, catatan progres, dan foto (SQLite + folder foto)."""
import io
import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

ENTRY_KINDS = {"catatan": "Catatan", "siram": "Siram", "pupuk": "Pupuk", "pangkas": "Pangkas",
               "pindah_pot": "Pindah pot", "panen": "Panen", "foto": "Foto progres"}
MAX_PHOTO_BYTES = 10 * 1024 * 1024
MAX_PHOTO_SIDE = 1280
MAX_PHOTO_PIXELS = 50_000_000  # ~foto HP 50 MP; mencegah gambar raksasa menghabiskan memori

_SCHEMA = """
CREATE TABLE IF NOT EXISTS garden_plants (
    id INTEGER PRIMARY KEY, plant_id TEXT NOT NULL, nickname TEXT NOT NULL, started_on TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS entries (
    id INTEGER PRIMARY KEY,
    garden_plant_id INTEGER NOT NULL REFERENCES garden_plants(id) ON DELETE CASCADE,
    kind TEXT NOT NULL, on_date TEXT NOT NULL, note TEXT NOT NULL, photo_path TEXT);
"""


class GardenError(ValueError):
    """Kesalahan input pengguna; pesannya siap ditampilkan."""


@dataclass(frozen=True)
class GardenPlant:
    id: int
    plant_id: str
    nickname: str
    started_on: date


@dataclass(frozen=True)
class Entry:
    id: int
    garden_plant_id: int
    kind: str
    on: date
    note: str
    photo_path: str | None


def _to_jpeg(photo: bytes) -> bytes:
    if len(photo) > MAX_PHOTO_BYTES:
        raise GardenError("Foto terlalu besar. Maksimal 10 MB.")
    try:
        with Image.open(io.BytesIO(photo)) as img:
            img.verify()
        with Image.open(io.BytesIO(photo)) as img:
            if img.width * img.height > MAX_PHOTO_PIXELS:
                raise GardenError("Resolusi foto terlalu besar. Gunakan foto biasa dari kamera HP.")
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((MAX_PHOTO_SIDE, MAX_PHOTO_SIDE))
            out = io.BytesIO()
            img.save(out, "JPEG", quality=88)
            return out.getvalue()
    except Image.DecompressionBombError:
        raise GardenError("Resolusi foto terlalu besar. Gunakan foto biasa dari kamera HP.") from None
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise GardenError("File ini bukan foto yang bisa dibaca. Gunakan JPG atau PNG.") from None


class GardenStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "photos").mkdir(parents=True, exist_ok=True)
        self._db = self.root / "garden.db"
        with closing(self._connect()) as con, con:
            con.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self._db)
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def add_plant(self, plant_id: str, nickname: str, started_on: date) -> int:
        if not nickname.strip():
            raise GardenError("Beri nama panggilan untuk tanamanmu.")
        with closing(self._connect()) as con, con:
            cur = con.execute("INSERT INTO garden_plants (plant_id, nickname, started_on) VALUES (?, ?, ?)",
                              (plant_id, nickname.strip(), started_on.isoformat()))
            return cur.lastrowid

    def list_plants(self) -> list[GardenPlant]:
        with closing(self._connect()) as con:
            rows = con.execute("SELECT id, plant_id, nickname, started_on FROM garden_plants ORDER BY id").fetchall()
        return [GardenPlant(r[0], r[1], r[2], date.fromisoformat(r[3])) for r in rows]

    def get_plant(self, gp_id: int) -> GardenPlant | None:
        return next((p for p in self.list_plants() if p.id == gp_id), None)

    def remove_plant(self, gp_id: int) -> None:
        photos = [e.photo_path for e in self.entries(gp_id) if e.photo_path]
        with closing(self._connect()) as con, con:
            con.execute("DELETE FROM garden_plants WHERE id = ?", (gp_id,))
        for rel in photos:
            (self.root / rel).unlink(missing_ok=True)

    def add_entry(self, gp_id: int, kind: str, on: date, note: str = "",
                  photo: bytes | None = None, today: date | None = None) -> int:
        today = today or date.today()
        plant = self.get_plant(gp_id)
        if plant is None:
            raise GardenError("Tanaman ini tidak ada di Kebunku.")
        if kind not in ENTRY_KINDS:
            raise GardenError("Jenis catatan tidak dikenal.")
        if on > today:
            raise GardenError("Tanggal catatan tidak boleh di masa depan.")
        if on < plant.started_on:
            raise GardenError("Tanggal catatan tidak boleh sebelum tanggal mulai tanam.")
        rel = None
        if photo is not None:
            jpeg = _to_jpeg(photo)
            rel = f"photos/{uuid.uuid4().hex}.jpg"
            (self.root / rel).write_bytes(jpeg)
        try:
            with closing(self._connect()) as con, con:
                cur = con.execute(
                    "INSERT INTO entries (garden_plant_id, kind, on_date, note, photo_path) VALUES (?, ?, ?, ?, ?)",
                    (gp_id, kind, on.isoformat(), note.strip(), rel))
                return cur.lastrowid
        except Exception:
            if rel:
                (self.root / rel).unlink(missing_ok=True)
            raise

    def entries(self, gp_id: int) -> list[Entry]:
        with closing(self._connect()) as con:
            rows = con.execute(
                "SELECT id, garden_plant_id, kind, on_date, note, photo_path FROM entries "
                "WHERE garden_plant_id = ? ORDER BY on_date DESC, id DESC", (gp_id,)).fetchall()
        return [Entry(r[0], r[1], r[2], date.fromisoformat(r[3]), r[4], r[5]) for r in rows]
