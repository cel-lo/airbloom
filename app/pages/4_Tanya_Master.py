import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402

from state import get_assistant, get_catalog, get_store  # noqa: E402

DISCLAIMER = ("Jawaban disusun dari panduan AirBloom dan bisa keliru. "
              "Untuk masalah serius, tanyakan ke penyuluh pertanian.")


def show(answer):
    if answer.status == "fallback":
        st.caption("Asisten sedang tidak tersedia, ini bagian panduan yang paling cocok:")
    st.markdown(answer.text)
    if answer.chunks:
        lines = []
        for i, c in enumerate(answer.chunks, start=1):
            links = ", ".join(f"[{s.title}]({s.url})" for s in c.sources)
            lines.append(f"[{i}] {c.title}" + (f": {links}" if links else ""))
        st.caption("Sumber:\n\n" + "\n\n".join(lines))


st.title("Tanya Master Tanaman")
st.caption(DISCLAIMER)
catalog, store = get_catalog(), get_store()
gp = st.selectbox("Tanaman", [None, *store.list_plants()],
                  format_func=lambda p: "Pertanyaan umum" if p is None else p.nickname)
plant = catalog.get(gp.plant_id) if gp else None
entries = store.entries(gp.id) if gp else []
if gp and any(e.kind == "cek_foto" for e in entries):
    st.caption("Hasil cek foto terakhir tanaman ini ikut dipakai sebagai konteks.")

history = st.session_state.setdefault(f"chat-{gp.id if gp else 'umum'}", [])
for question, answer in history:
    st.chat_message("user").markdown(question)
    with st.chat_message("assistant"):
        show(answer)

question = st.chat_input("Tanyakan sesuatu tentang tanamanmu")
if question:
    st.chat_message("user").markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Sedang mencari di panduan..."):
            answer = get_assistant().answer(question, plant, entries)
        show(answer)
    history.append((question, answer))
