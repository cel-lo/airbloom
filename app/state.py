"""Akses bersama ke katalog dan Kebunku untuk semua halaman."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from airbloom.catalog import Catalog, check_data  # noqa: E402
from airbloom.garden import GardenStore  # noqa: E402


@st.cache_resource
def _load(data_dir: str) -> tuple[Catalog | None, list[str]]:
    problems = check_data(Path(data_dir))
    return (None if problems else Catalog.load(Path(data_dir))), problems


def get_catalog() -> Catalog:
    catalog, problems = _load(os.environ.get("AIRBLOOM_DATA_DIR", str(ROOT / "data")))
    if problems:
        st.error("Data tanaman bermasalah, perbaiki dulu sebelum aplikasi bisa dipakai:\n\n"
                 + "\n".join(f"- {p}" for p in problems))
        st.stop()
    return catalog


def get_store() -> GardenStore:
    return GardenStore(Path(os.environ.get("AIRBLOOM_USER_DIR", ROOT / "data" / "user")))


@st.cache_resource
def _load_model(model_dir: str, data_dir: str):
    from airbloom.disease import DiseaseModel, ModelNotReady
    from airbloom.disease_classes import load_classes
    try:
        return DiseaseModel.load(Path(model_dir), load_classes(Path(data_dir))), None
    except (ModelNotReady, ImportError):
        return None, "Fitur cek foto belum siap di komputer ini."
    except ValueError as e:
        return None, f"Fitur cek foto belum siap: {e}"
    except Exception:  # file model rusak/setengah tertulis atau arsitektur tidak cocok
        return None, "Fitur cek foto belum siap: file model rusak. Latih ulang atau salin ulang modelnya."


def get_disease_model():
    """(model, None) atau (None, pesan untuk pengguna)."""
    return _load_model(os.environ.get("AIRBLOOM_MODEL_DIR", str(ROOT / "models" / "disease")),
                       os.environ.get("AIRBLOOM_DATA_DIR", str(ROOT / "data")))
