import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402

from kebun3d import kebun3d  # noqa: E402
from state import get_catalog, get_store  # noqa: E402

from airbloom.garden import ENTRY_KINDS, GardenError  # noqa: E402
from airbloom.garden3d import load_layout, scene_tiles, update_layout  # noqa: E402
from airbloom.reminders import format_date, watering_status  # noqa: E402

st.title("Kebunku")
catalog, store = get_catalog(), get_store()
plants = store.list_plants()
ids = [p.id for p in plants]
if plants and st.session_state.get("pilih") not in plants:
    st.session_state.pilih = plants[0]
all_entries = {p.id: store.entries(p.id) for p in plants}
ev = kebun3d(scene_tiles([(p, catalog.get(p.plant_id), all_entries[p.id]) for p in plants], date.today()),
             selected=st.session_state.pilih.id if plants else None, layout=load_layout(store.root, ids))
if ev and ev.get("t") != st.session_state.get("_klik_t"):  # kejadian baru dari kebun 3D
    st.session_state._klik_t = ev["t"]
    if ev.get("type") == "atur":
        update_layout(store.root, ev.get("layout"), ids)
        st.rerun()  # ganti tema mengisi hiasan template; kebun perlu digambar ulang
    elif ev.get("type") == "kosong":
        st.info("Bedeng ini masih kosong. Tambahkan tanaman dari Katalog; tanaman baru otomatis menempati bedeng kosong.")
    elif plants:
        st.session_state.pilih = next((p for p in plants if p.id == ev.get("id")), st.session_state.pilih)
if not plants:
    st.info("Kebunku masih kosong. Tambahkan tanaman dari Katalog.")
    st.stop()

gp = st.selectbox("Tanaman", plants, format_func=lambda p: p.nickname, key="pilih")
plant = catalog.get(gp.plant_id)
entries = all_entries[gp.id]
st.subheader(gp.nickname)
st.caption(f"{plant.local_name if plant else gp.plant_id} · mulai tanam {format_date(gp.started_on)}")
if plant:
    status = watering_status(plant, gp, entries, date.today())
    (st.warning if status.days_overdue else st.info)(status.message)

with st.form("catat", clear_on_submit=True):
    st.markdown("**Catat perkembangan**")
    kind = st.selectbox("Jenis", [k for k in ENTRY_KINDS if k != "cek_foto"], format_func=ENTRY_KINDS.get)
    on = st.date_input("Tanggal", value=date.today(), min_value=gp.started_on, max_value=date.today())
    note = st.text_area("Catatan", placeholder="contoh: muncul daun baru, ada bercak kuning")
    photo = st.file_uploader("Foto (opsional)", type=["jpg", "jpeg", "png"])
    if st.form_submit_button("Simpan"):
        try:
            store.add_entry(gp.id, kind, on, note, photo.getvalue() if photo else None)
            st.rerun()
        except GardenError as e:
            st.error(str(e))

st.markdown("**Riwayat**")
if not entries:
    st.caption("Belum ada catatan.")
for e in entries:
    st.markdown(f"**{format_date(e.on)} · {ENTRY_KINDS[e.kind]}**" + (f"  \n{e.note}" if e.note else ""))
    if e.photo_path:
        st.image(str(store.root / e.photo_path), width=320)

with st.expander("Hapus tanaman ini"):
    st.warning("Semua catatan dan foto tanaman ini akan ikut terhapus dan tidak bisa dikembalikan.")
    if st.checkbox("Saya yakin", key=f"yakin-{gp.id}") and st.button("Hapus"):
        store.remove_plant(gp.id)
        st.rerun()
