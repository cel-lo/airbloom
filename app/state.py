"""Akses bersama ke katalog dan Kebunku untuk semua halaman."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from airbloom import services  # noqa: E402
from airbloom.catalog import Catalog  # noqa: E402
from airbloom.garden import GardenStore  # noqa: E402


@st.cache_resource
def _load(data_dir: str):
    return services.load_catalog(Path(data_dir))


def get_catalog() -> Catalog:
    catalog, problems = _load(str(services.data_dir()))
    if problems:
        st.error("Data tanaman bermasalah, perbaiki dulu sebelum aplikasi bisa dipakai:\n\n"
                 + "\n".join(f"- {p}" for p in problems))
        st.stop()
    return catalog


def get_store() -> GardenStore:
    return services.get_store()


@st.cache_resource
def _load_model(model_dir: str, data_dir: str):
    return services.load_disease_model(Path(model_dir), Path(data_dir))


def get_disease_model():
    """(model, None) atau (None, pesan untuk pengguna)."""
    return _load_model(str(services.model_dir()), str(services.data_dir()))


@st.cache_resource
def _load_retriever(data_dir: str, rag_dir: str, embed_kind: str):
    return services.load_retriever(Path(data_dir), Path(rag_dir), embed_kind)


def get_assistant():
    data, rag, embed = services.rag_settings()
    return services.make_assistant(get_catalog(), *_load_retriever(str(data), str(rag), embed))
