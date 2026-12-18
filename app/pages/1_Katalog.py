import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402

import ui  # noqa: E402
from state import get_catalog, get_store  # noqa: E402

from airbloom.garden import GardenError  # noqa: E402
from airbloom.kb import GROUPS, LIGHTS, LOCATIONS  # noqa: E402

DIFFICULTY = {1: "Mudah", 2: "Sedang", 3: "Perlu perhatian", None: "Belum diketahui"}
ANY = "Semua"

ui.page("Katalog")
catalog = get_catalog()
box = st.container(border=True)
box.title("Katalog tanaman")
text = box.text_input("Cari nama tanaman", key="cari", placeholder="contoh: cabe, selada, lidah mertua")
c1, c2, c3 = box.columns(3)
group = c1.selectbox("Kelompok", [ANY, *GROUPS], format_func=lambda k: GROUPS.get(k, k))
location = c2.selectbox("Tempat", [ANY, *LOCATIONS], format_func=lambda k: LOCATIONS.get(k, k))
light = c3.selectbox("Cahaya", [ANY, *LIGHTS], format_func=lambda k: LIGHTS.get(k, k))

pick = lambda v: None if v == ANY else v  # noqa: E731
plants = catalog.search(text, pick(group), pick(location), pick(light))
box.caption(f"{len(plants)} tanaman ditemukan.")

grid = st.columns(2, gap="medium")
for i, plant in enumerate(plants):
    with grid[i % 2], st.container(border=True):
        st.subheader(plant.local_name)
        st.caption(f"*{plant.scientific_name}* · {GROUPS[plant.group]} · "
                   f"{', '.join(LOCATIONS[x] for x in plant.locations)} · "
                   f"{', '.join(LIGHTS[x] for x in plant.lights)} · Perawatan: {DIFFICULTY[plant.difficulty]}")
        with st.expander("Panduan perawatan"):
            for section in catalog.guide(plant.id).sections:
                st.markdown(f"**{section.title}**\n\n{section.text}")
                st.caption("Sumber: " + "; ".join(f"[{s.title}]({s.url})" for s in section.sources))
        with st.expander("Tambah ke Kebunku"):
            with st.form(f"add-{plant.id}"):
                nickname = st.text_input("Nama panggilan", value=plant.local_name)
                started = st.date_input("Mulai tanam", value=date.today(), max_value=date.today())
                if st.form_submit_button("Tambahkan"):
                    try:
                        get_store().add_plant(plant.id, nickname, started)
                        st.success(f"{nickname} masuk ke Kebunku.")
                    except GardenError as e:
                        st.error(str(e))
