import io
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402
from PIL import Image  # noqa: E402

from state import get_catalog, get_disease_model, get_store  # noqa: E402

from airbloom.disease import MSG_UNSUPPORTED  # noqa: E402
from airbloom.garden import GardenError, normalize_photo  # noqa: E402

st.title("Cek Foto Daun")
st.caption("Ini perkiraan dari foto, bukan diagnosis pasti.")
catalog, store = get_catalog(), get_store()
plants = store.list_plants()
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

st.markdown("Foto satu daun yang bergejala dari dekat, dengan cahaya terang.")
photo = st.file_uploader("Foto daun", type=["jpg", "jpeg", "png"])
key = f"hasil-{gp.id}"
if photo and st.button("Cek"):
    try:
        jpeg = normalize_photo(photo.getvalue())
        st.session_state[key] = (jpeg, model.diagnose(Image.open(io.BytesIO(jpeg)), gp.plant_id))
    except GardenError as e:
        st.error(str(e))

if key in st.session_state:
    jpeg, d = st.session_state[key]
    st.image(jpeg, width=320)
    (st.success if d.status == "ok" else st.warning)(d.message)
    if d.status == "ok":
        for cls, p in d.top:
            st.markdown(f"- {cls.name}: {p:.0%}")
        best = d.top[0][0]
        st.markdown(best.summary)
        for a in best.actions:
            st.markdown(f"- {a}")
        if best.sources:
            st.caption("Sumber: " + "; ".join(f"[{s.title}]({s.url})" for s in best.sources))
    else:
        with st.expander("Lihat perkiraan"):
            for cls, p in d.top:
                st.markdown(f"- {cls.name}: {p:.0%}")
    if st.button("Simpan ke riwayat"):
        best, p = d.top[0]
        note = (f"Cek foto: kemungkinan {best.name} ({p:.0%})" if d.status == "ok" else "Cek foto: belum yakin")
        try:
            store.add_entry(gp.id, "cek_foto", date.today(), note, jpeg)
            del st.session_state[key]
            st.success("Tersimpan di riwayat Kebunku.")
        except GardenError as e:
            st.error(str(e))
