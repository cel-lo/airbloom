import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402

from state import get_catalog, get_store  # noqa: E402

from airbloom.garden import GardenError  # noqa: E402
from airbloom.kb import GROUPS, LIGHTS, LOCATIONS  # noqa: E402
from airbloom.rag.llm import get_llm_chain  # noqa: E402
from airbloom.rec.criteria import FIELDS, Criteria, extract_criteria, missing_required  # noqa: E402
from airbloom.rec.explain import explain  # noqa: E402
from airbloom.rec.rank import recommend  # noqa: E402

ANY = "-"  # pilihan "Tidak masalah"; None di selectbox berarti "belum dipilih"
CHOICES = {  # field → (label, pilihan, teks pilihan)
    "location": ("Tempat menanam", list(LOCATIONS), LOCATIONS),
    "light": ("Cahaya di tempat itu", list(LIGHTS), LIGHTS),
    "time": ("Waktu luang untuk merawat", [ANY, "sedikit", "sedang", "banyak"],
             {ANY: "Tidak masalah", "sedikit": "Sedikit (sering sibuk)", "sedang": "Sedang", "banyak": "Banyak"}),
    "goal": ("Tujuan", [ANY, "pangan", "hias", "keduanya"],
             {ANY: "Tidak masalah", "pangan": "Untuk dimakan", "hias": "Tanaman hias", "keduanya": "Keduanya"}),
    "hot": ("Tempatnya panas?", [ANY, True, False], {ANY: "Tidak masalah", True: "Ya, panas", False: "Tidak"}),
    "quick_harvest": ("Ingin cepat panen?", [ANY, True, False], {ANY: "Tidak masalah", True: "Ya", False: "Tidak"}),
}
NAMES = {"location": "tempat menanam", "light": "cahaya"}

st.title("Cari tanaman yang cocok")
st.caption("Ceritakan tempat dan kebiasaanmu, atau langsung isi pilihan di bawah. "
           "Saran disusun dari data katalog AirBloom.")
catalog = get_catalog()
OPTIONAL = [f for f in FIELDS if f not in NAMES]
for f in FIELDS:
    st.session_state.setdefault(f"f_{f}", ANY if f in OPTIONAL else None)

story = st.text_area("Ceritakan kondisimu", key="cerita",
                     placeholder="contoh: kos, balkon panas siang, sering pergi, pengen sayur")
if st.button("Isi dari cerita", key="isi") and story.strip():
    with st.spinner("Membaca ceritamu..."):
        llms = get_llm_chain()
        result = extract_criteria(story, llms)  # cerita tidak disimpan ke disk
    for f in FIELDS:
        value = getattr(result.criteria, f)
        st.session_state[f"f_{f}"] = ANY if value is None and f in OPTIONAL else value
    st.session_state.pop("saran", None)
    if llms and result.brain == "kata-kunci":
        st.caption("Asisten sedang tidak tersedia, ceritamu dibaca dengan cara sederhana.")
    st.info("Periksa lagi pilihan di bawah sebelum mencari.")

for f, (label, options, names) in CHOICES.items():
    st.selectbox(label, options, key=f"f_{f}", format_func=lambda v, n=names: n[v],
                 placeholder="Pilih dulu", on_change=lambda: st.session_state.pop("saran", None))

if st.button("Cari tanaman", key="cari_tanaman", type="primary"):
    criteria = Criteria(**{f: None if st.session_state[f"f_{f}"] == ANY else st.session_state[f"f_{f}"]
                          for f in FIELDS})
    missing = missing_required(criteria)
    if missing:
        st.session_state.pop("saran", None)
        st.warning(f"Aku belum tahu {' dan '.join(NAMES[m] for m in missing)}-nya. Pilih dulu di atas, ya. "
                   "Aku tidak mau menebak.")
    else:
        rec = recommend(catalog.plants, criteria)
        with st.spinner("Menyusun alasan..."):
            reasons, _ = explain(rec.items, get_llm_chain())
        st.session_state["saran"] = (rec, reasons)

if "saran" in st.session_state:
    rec, reasons = st.session_state["saran"]
    if len(rec.items) < 5:
        head = (f"Hanya {len(rec.items)} tanaman cocok." if rec.items
                else "Belum ada tanaman di katalog yang cocok.")
        st.info(f"{head} Yang membatasi: {'; '.join(rec.limiting)}.")
    store = get_store()
    for s in rec.items:
        p = s.plant
        st.subheader(p.local_name)
        st.markdown(reasons[p.id])
        st.caption(f"*{p.scientific_name}* · {GROUPS[p.group]}")
        if st.button("Tambah ke Kebunku", key=f"add-{p.id}"):
            try:
                store.add_plant(p.id, p.local_name, date.today())
                st.success(f"{p.local_name} masuk ke Kebunku. Catat perkembangannya di halaman Kebunku.")
            except GardenError as e:
                st.error(str(e))
