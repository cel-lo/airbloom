import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402

import ui  # noqa: E402
from state import get_catalog, get_store  # noqa: E402

from airbloom.garden import ENTRY_KINDS, GardenError  # noqa: E402
from airbloom.garden3d import plant_status  # noqa: E402
from airbloom.reminders import format_date, watering_status  # noqa: E402

ui.page("Kebunku")
catalog, store = get_catalog(), get_store()
plants = store.list_plants()
if plants and st.session_state.get("pilih") not in plants:
    st.session_state.pilih = plants[0]
all_entries = {p.id: store.entries(p.id) for p in plants}

with st.container(border=True):
    c1, c2 = st.columns([4, 1], vertical_alignment="center")
    c1.title("Kebunku")
    c1.caption(f"{len(plants)} tanaman di kebun 3D-mu. Klik tanaman untuk melihat detailnya.")
    if c2.button("➕ Tambah dari Katalog", type="primary", use_container_width=True):
        st.switch_page("pages/1_Katalog.py")

left, right = st.columns([1.9, 1], gap="medium")
with left, st.container(border=True):
    ev = ui.garden(store, catalog, plants, all_entries, st.session_state.pilih.id if plants else None)
    if ev and ev.get("type") == "kosong":
        st.info("Bedeng ini masih kosong. Tambahkan tanaman dari Katalog; tanaman baru otomatis menempati bedeng kosong.")
    elif ev and plants:
        st.session_state.pilih = next((p for p in plants if p.id == ev.get("id")), st.session_state.pilih)

with right, st.container(border=True):
    if not plants:
        st.info("Kebunku masih kosong. Tambahkan tanaman dari Katalog.")
        st.stop()
    gp = st.selectbox("Tanaman", plants, format_func=lambda p: p.nickname, key="pilih")
    plant = catalog.get(gp.plant_id)
    entries = all_entries[gp.id]
    status = plant_status(plant, gp, entries, date.today())
    kind = {"perlu_dicek": "warn", "haus": "warn", "siap_panen": "ok"}.get(status, "info")
    ui.html(f'<span class="ab-pill {kind}">{ui.ICONS[status]} {ui.STATUS_TEXT[status]}</span>')
    st.subheader(gp.nickname)
    st.caption(f"{plant.local_name if plant else gp.plant_id}"
               + (f" · *{plant.scientific_name}*" if plant else "") + f" · mulai tanam {format_date(gp.started_on)}")
    s = st.columns(3)
    s[0].markdown(ui.stat("hari umur", (date.today() - gp.started_on).days), unsafe_allow_html=True)
    s[1].markdown(ui.stat("catatan", len(entries)), unsafe_allow_html=True)
    s[2].markdown(ui.stat("cek foto", sum(e.kind == "cek_foto" for e in entries)), unsafe_allow_html=True)
    if plant:
        w = watering_status(plant, gp, entries, date.today())
        (st.warning if w.days_overdue else st.info)(w.message)

    st.markdown("**Riwayat**")
    if not entries:
        st.caption("Belum ada catatan.")
    for e in entries:
        st.markdown(f"**{ENTRY_KINDS[e.kind]}** · {format_date(e.on)}" + (f"  \n{e.note}" if e.note else ""))
        if e.photo_path:
            st.image(str(store.root / e.photo_path), width=240)

    with st.form("catat", clear_on_submit=True):
        st.markdown("**Tambah catatan**")
        c1, c2 = st.columns(2)
        kind = c1.selectbox("Jenis", [k for k in ENTRY_KINDS if k != "cek_foto"], format_func=ENTRY_KINDS.get)
        on = c2.date_input("Tanggal", value=date.today(), min_value=gp.started_on, max_value=date.today())
        note = st.text_area("Catatan", placeholder="contoh: muncul daun baru, ada bercak kuning",
                            label_visibility="collapsed")
        photo = st.file_uploader("Foto (opsional)", type=["jpg", "jpeg", "png"])
        if st.form_submit_button("Simpan catatan", type="primary", use_container_width=True):
            try:
                store.add_entry(gp.id, kind, on, note, photo.getvalue() if photo else None)
                st.rerun()
            except GardenError as e:
                st.error(str(e))

    with st.expander("Hapus tanaman ini"):
        st.warning("Semua catatan dan foto tanaman ini akan ikut terhapus dan tidak bisa dikembalikan.")
        if st.checkbox("Saya yakin", key=f"yakin-{gp.id}") and st.button("Hapus"):
            store.remove_plant(gp.id)
            st.rerun()
