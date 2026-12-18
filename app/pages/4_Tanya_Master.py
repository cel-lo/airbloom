import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st  # noqa: E402

import ui  # noqa: E402
from state import get_assistant, get_catalog, get_store  # noqa: E402

DISCLAIMER = ("Jawaban disusun dari panduan AirBloom dan bisa keliru. "
              "Untuk masalah serius, tanyakan ke penyuluh pertanian.")
EXAMPLES = ["Berapa hari sekali cabai disiram?", "Kapan tomat bisa dipanen?", "Kenapa daun selada layu siang hari?"]


def show(answer):
    if answer.status == "dose":
        ui.html('<span class="ab-pill warn">🛡 Aturan keamanan</span>')
    if answer.status == "fallback":
        st.caption("Asisten sedang tidak tersedia, ini bagian panduan yang paling cocok:")
    st.markdown(answer.text)
    if answer.chunks:
        lines = []
        for i, c in enumerate(answer.chunks, start=1):
            links = ", ".join(f"[{s.title}]({s.url})" for s in c.sources)
            lines.append(f"[{i}] {c.title}" + (f": {links}" if links else ""))
        st.caption("Sumber:\n\n" + "\n\n".join(lines))
    if answer.brain:
        st.caption(f"dijawab oleh {answer.brain}")


ui.page("Tanya Master")
catalog, store = get_catalog(), get_store()
side, chat = st.columns([1, 2.6], gap="medium")
with side:
    with st.container(border=True):
        gp = st.selectbox("Tanya tentang", [None, *store.list_plants()],
                          format_func=lambda p: "Pertanyaan umum" if p is None else p.nickname)
        plant = catalog.get(gp.plant_id) if gp else None
        entries = store.entries(gp.id) if gp else []
        checks = [e for e in entries if e.kind == "cek_foto"]
        if checks:
            last = max(checks, key=lambda e: (e.on, e.id))
            ui.html(f'<div class="ab-stat"><b>📷 Ikut dipakai sebagai konteks</b><br>'
                    f'<small style="color:#5b6b60">{escape(last.note)}</small></div>')
            st.caption("Hasil cek foto terakhir tanaman ini ikut dipakai sebagai konteks.")
    with st.container(border=True):
        ui.html('<div style="font-size:.85rem;color:#166534">🛡 Master hanya menjawab dari panduan bersumber '
                'dan tidak pernah memberi dosis obat.</div>')

with chat, st.container(border=True):
    ui.html('<div style="display:flex;gap:12px;align-items:center"><div class="ab-logo">🌿</div>'
            '<div><b style="font-size:1.1rem">Tanya Master Tanaman</b></div></div>')
    st.caption(DISCLAIMER)
    history = st.session_state.setdefault(f"chat-{gp.id if gp else 'umum'}", [])
    box = st.container(height=520, border=False)
    for question, answer in history:
        box.chat_message("user").markdown(question)
        with box.chat_message("assistant", avatar="🌿"):
            show(answer)
    pick = None
    if not history:
        c = st.columns(len(EXAMPLES))
        for col, q in zip(c, EXAMPLES):
            if col.button(q, key=f"contoh-{q}", use_container_width=True):
                pick = q
    question = st.chat_input("Tanyakan sesuatu tentang tanamanmu") or pick
    if question:
        box.chat_message("user").markdown(question)
        with box.chat_message("assistant", avatar="🌿"):
            with st.spinner("Sedang mencari di panduan..."):
                answer = get_assistant().answer(question, plant, entries)
            show(answer)
        history.append((question, answer))
