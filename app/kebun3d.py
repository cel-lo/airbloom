"""Komponen Streamlit untuk kebun 3D (three.js, file lokal di components/kebun3d)."""
from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component("kebun3d", path=str(Path(__file__).parent / "components" / "kebun3d"))


def kebun3d(tiles: list[dict], selected: int | None, key: str = "kebun3d") -> dict | None:
    """Menggambar kebun; mengembalikan {"id", "t"} saat pengguna mengklik tanaman, selain itu None."""
    return _component(tiles=tiles, selected=selected, key=key, default=None)
