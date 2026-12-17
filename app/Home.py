import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import streamlit as st  # noqa: E402

from state import get_catalog, get_store  # noqa: E402

from airbloom.reminders import watering_status  # noqa: E402

st.set_page_config(page_title="AirBloom", page_icon="🌱")
st.title("AirBloom")
st.markdown("Teman merawat tanaman: pilih tanaman yang cocok, catat perkembangannya, dan dapatkan pengingat.")
c0, c1, c2, c3, c4 = st.columns(5)
c0.page_link("pages/0_Saran_Tanaman.py", label="Cari tanaman cocok")
c1.page_link("pages/1_Katalog.py", label="Jelajahi katalog")
c2.page_link("pages/2_Kebunku.py", label="Buka Kebunku")
c3.page_link("pages/3_Cek_Foto.py", label="Cek foto daun")
c4.page_link("pages/4_Tanya_Master.py", label="Tanya master")

st.subheader("Pengingat siram")
catalog, store = get_catalog(), get_store()
rows = []
for gp in store.list_plants():
    plant = catalog.get(gp.plant_id)
    if plant:
        rows.append((gp, watering_status(plant, gp, store.entries(gp.id), date.today())))
if not rows:
    st.caption("Belum ada tanaman di Kebunku.")
for gp, status in sorted(rows, key=lambda r: -r[1].days_overdue):
    (st.warning if status.days_overdue else st.info)(f"**{gp.nickname}**: {status.message}")
