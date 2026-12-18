"""Korpus potongan untuk retrieval: satu bagian panduan atau satu kartu penyakit per potongan."""
from dataclasses import dataclass
from pathlib import Path

from airbloom.catalog import Catalog, parse_guide
from airbloom.disease_classes import load_classes
from airbloom.kb import Source


@dataclass(frozen=True)
class Chunk:
    id: str
    plant_id: str | None
    title: str
    text: str
    sources: tuple[Source, ...]


def build_corpus(data_dir: Path) -> list[Chunk]:
    data_dir = Path(data_dir)
    catalog = Catalog.load(data_dir)
    chunks = []
    for plant in catalog.plants:
        for s in catalog.guide(plant.id).sections:
            chunks.append(Chunk(f"guide:{plant.id}:{s.title}", plant.id, f"{plant.local_name} — {s.title}",
                                f"{plant.local_name} — {s.title}: {s.text}", s.sources))
    if (data_dir / "umum.md").is_file():  # dasar berkebun: tidak terikat satu tanaman, ikut di setiap pencarian
        for s in parse_guide("umum", (data_dir / "umum.md").read_text(encoding="utf-8")).sections:
            chunks.append(Chunk(f"guide:umum:{s.title}", None, f"Umum — {s.title}", f"Dasar berkebun — {s.title}: {s.text}",
                                s.sources))
    if (data_dir / "disease" / "classes.json").is_file():
        for c in load_classes(data_dir):
            plant = catalog.get(c.plant_id)
            name = plant.local_name if plant else c.plant_id
            body = " ".join([c.summary, *c.actions])
            chunks.append(Chunk(f"disease:{c.id}", c.plant_id, f"{name} — {c.name}",
                                f"{name} — {c.name}: {body}", c.sources))
    return sorted(chunks, key=lambda c: c.id)
