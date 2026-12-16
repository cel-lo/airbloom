"""Akses bersama ke katalog dan Kebunku untuk semua halaman."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from airbloom.catalog import Catalog  # noqa: E402
from airbloom.garden import GardenStore  # noqa: E402


@st.cache_resource
def get_catalog() -> Catalog:
    return Catalog.load(ROOT / "data")


def get_store() -> GardenStore:
    return GardenStore(Path(os.environ.get("AIRBLOOM_USER_DIR", ROOT / "data" / "user")))
