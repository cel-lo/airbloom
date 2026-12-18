import io
import sys
from datetime import date
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402
from PIL import Image  # noqa: E402

import ui  # noqa: E402
from state import get_catalog, get_disease_model, get_store  # noqa: E402

from airbloom.disease import MSG_UNSUPPORTED  # noqa: E402
from airbloom.garden import GardenError, normalize_photo  # noqa: E402
from airbloom.reminders import format_date  # noqa: E402


def steps(n: int) -> str:
    names = ["Pilih tanaman", "Unggah foto", "Hasil"]
    parts = [f'<span class="s{" on" if i < n else ""}"><span class="d">{"✓" if i < n - 1 else i + 1}</span>{t}</span>'
             for i, t in enumerate(names)]
    return '<div class="ab-steps">' + '<span class="ln"></span>'.join(parts) + "</div>"


ui.page("Cek Foto")
catalog, store = get_catalog(), get_store()
plants = store.list_plants()
head = st.container(border=True)
c1, c2 = head.columns([2, 1.4], vertical_alignment="center")
c1.title("Cek Foto Daun")
c1.caption("Ini perkiraan dari foto, bukan diagnosis pasti.")
step = c2.empty()
step.markdown(steps(1), unsafe_allow_html=True)

left, right = st.columns([1, 1.35], gap="medium")
with left, st.container(border=True):
    if not plants:
        st.info("Tambahkan tanaman ke Kebunku dulu.")
        st.stop()
    gp = st.selectbox("Tanaman yang difoto", plants, format_func=lambda p: p.nickname)
    plant = catalog.get(gp.plant_id)
    if not (plant and plant.supported_by_disease_model):
        st.info(MSG_UNSUPPORTED)
        st.stop()
    model, problem = get_disease_model()
    if problem:
        st.warning(problem)
        st.stop()
    photo = st.file_uploader("Foto daun", type=["jpg", "jpeg", "png"])
    key = f"hasil-{gp.id}"
    if photo:
        step.markdown(steps(2), unsafe_allow_html=True)
        st.image(photo, use_container_width=True)
    if photo and st.button("📷 Cek", type="primary", use_container_width=True):
        try:
            jpeg = normalize_photo(photo.getvalue())
            st.session_state[key] = (jpeg, model.diagnose(Image.open(io.BytesIO(jpeg)), gp.plant_id))
        except GardenError as e:
            st.error(str(e))
    st.caption("Foto satu daun yang bergejala dari dekat, dengan cahaya terang.")

with right:
    if key not in st.session_state:
        with st.container(border=True):
            st.markdown("### Hasil perkiraan")
            st.caption("Unggah foto daun lalu tekan Cek. Hasilnya muncul di sini.")
    else:
        step.markdown(steps(3), unsafe_allow_html=True)
        jpeg, d = st.session_state[key]
        best, p = d.top[0]
        with st.container(border=True):
            ui.html('<span class="ab-pill warn" style="float:right">Bukan diagnosis pasti</span>'
                    '<small style="color:#5b6b60;letter-spacing:.06em">HASIL PERKIRAAN</small>')
            ui.html(f'<div style="color:#5b6b60;margin-top:8px">'
                    f'{"Kemungkinan besar" if d.status == "ok" else "Belum yakin"}</div>'
                    f'<div style="font-size:2rem;font-weight:800;line-height:1.2">{escape(best.name)}</div>')
            ui.html("".join(f'<div style="display:flex;font-size:.88rem;margin-top:8px"><span>{escape(c.name)}</span>'
                            f'<b style="margin-left:auto">{q:.0%}</b></div>{ui.bar(q, warn=not c.healthy)}'
                            for c, q in d.top))
            (st.success if d.status == "ok" else st.warning)(d.message)
            if d.status == "ok":
                st.markdown(best.summary)
        if d.status == "ok" and best.actions:
            with st.container(border=True):
                st.markdown("### Yang bisa dilakukan")
                ui.html("".join(f'<div style="display:flex;align-items:flex-start;margin:8px 0">'
                                f'<span class="ab-num">{i}</span><span>{escape(a)}</span></div>'
                                for i, a in enumerate(best.actions, start=1)))
                if best.sources:
                    st.caption("Sumber: " + "; ".join(f"[{s.title}]({s.url})" for s in best.sources))
        b1, b2 = st.columns(2)
        if b1.button("💾 Simpan ke riwayat", type="primary", use_container_width=True):
            note = (f"Cek foto: kemungkinan {best.name} ({p:.0%})" if d.status == "ok" else "Cek foto: belum yakin")
            try:
                store.add_entry(gp.id, "cek_foto", date.today(), note, jpeg)
                del st.session_state[key]
                st.success("Tersimpan di riwayat Kebunku.")
            except GardenError as e:
                st.error(str(e))
        if b2.button("💬 Tanya Master tentang ini", use_container_width=True):
            st.switch_page("pages/4_Tanya_Master.py")

    history = [e for e in store.entries(gp.id) if e.kind == "cek_foto"]
    if history:
        with st.container(border=True):
            st.markdown(f"**Riwayat cek** · {gp.nickname}")
            cols = st.columns(3)
            for col, e in zip(cols, history[:3]):
                if e.photo_path:
                    col.image(str(store.root / e.photo_path), use_container_width=True)
                col.caption(f"{e.note.removeprefix('Cek foto: ')} · {format_date(e.on)}")
    st.caption("Tidak ada dosis obat. Untuk obat, tanyakan ke penyuluh.")
