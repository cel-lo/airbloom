"""Komponen Streamlit untuk kebun 3D (three.js, file lokal di components/kebun3d)."""
from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component("kebun3d", path=str(Path(__file__).parent / "components" / "kebun3d"))


def kebun3d(tiles: list[dict], selected: int | None, layout: dict, focus: list[str] | None = None,
            key: str = "kebun3d") -> dict | None:
    """Menggambar kebun. Mengembalikan kejadian terakhir dari pengguna, selain itu None:
    {"type": "pilih", "id"} klik tanaman, {"type": "kosong"} klik bedeng kosong,
    {"type": "atur", "layout"} tata letak/tema/waktu diubah. Semua membawa "t" (waktu klik).
    focus: daftar status yang disorot; label tanaman lain diredupkan. None = semua."""
    return _component(tiles=tiles, selected=selected, layout=layout, focus=focus, key=key, default=None)
