import sys
from datetime import date
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import streamlit as st  # noqa: E402

import ui  # noqa: E402
from state import get_catalog, get_store  # noqa: E402

from airbloom.garden import ENTRY_KINDS  # noqa: E402
from airbloom.garden3d import plant_status  # noqa: E402
from airbloom.kb import GROUPS  # noqa: E402
from airbloom.reminders import format_date, watering_status  # noqa: E402

ui.page("Dashboard Kebun")
catalog, store = get_catalog(), get_store()
today = date.today()
plants = store.list_plants()
entries = {p.id: store.entries(p.id) for p in plants}
info = {p.id: catalog.get(p.plant_id) for p in plants}
status = {p.id: plant_status(info[p.id], p, entries[p.id], today) for p in plants}
FOCUS = {"💧 Siram": ["haus"], "🌱 Tumbuh": ["sehat"], "🧺 Panen": ["siap_panen"], "⚠️ Penyakit": ["perlu_dicek"]}

left, right = st.columns([2.4, 1], gap="medium")
with left, st.container(border=True):
    c1, c2 = st.columns([1, 3], vertical_alignment="center")
    c1.markdown("**Peta Kebunku**")
    pick = c2.segmented_control("Sorot", list(FOCUS), key="sorot", label_visibility="collapsed")
    ev = ui.garden(store, catalog, plants, entries, None, FOCUS.get(pick), key="peta")
    if ev and ev.get("type") == "pilih":
        st.session_state.pilih = next((p for p in plants if p.id == ev.get("id")), None)
        st.switch_page("pages/2_Kebunku.py")
    elif ev and ev.get("type") == "kosong":
        st.info("Bedeng ini masih kosong. Tambahkan tanaman dari Katalog.")

with right, st.container(border=True):
    st.markdown("### Ringkasan Kebun")
    st.caption(format_date(today))
    n = len(plants)
    thirsty = [p for p in plants if status[p.id] == "haus"]
    sick = [p for p in plants if status[p.id] == "perlu_dicek"]
    a, b = st.columns(2)
    a.markdown(ui.stat("Tanaman aktif", n, " tanaman"), unsafe_allow_html=True)
    b.markdown(ui.stat("Perlu disiram", len(thirsty), " tanaman",
                       "Sesuai jadwal" if not thirsty else "Siram hari ini", "ok" if not thirsty else "warn"),
               unsafe_allow_html=True)
    healthy = n - len(sick)
    a, b = st.columns(2)
    a.markdown(ui.stat("Siap panen", sum(s == "siap_panen" for s in status.values()), " tanaman"),
               unsafe_allow_html=True)
    b.markdown(ui.stat("Kesehatan kebun", f"{healthy / n:.0%}" if n else "–", "",
                       f"{healthy} dari {n} sehat" if n else "belum ada", "info"), unsafe_allow_html=True)

    checks = sorted(((e, p) for p in plants for e in entries[p.id] if e.kind == "cek_foto"),
                    key=lambda x: (x[0].on, x[0].id), reverse=True)
    if checks:
        e, p = checks[0]
        ui.html(f'<div class="ab-stat" style="margin-top:12px"><div class="k">Hasil cek foto · '
                f'{format_date(e.on)}</div><b>{escape(p.nickname)}</b><br>'
                f'<span style="color:#c2410c;font-size:.85rem">{escape(e.note)}</span></div>')
    growing = [(p, (today - p.started_on).days, info[p.id].days_to_harvest) for p in plants
               if info[p.id] and info[p.id].days_to_harvest and (today - p.started_on).days < info[p.id].days_to_harvest]
    if growing:
        p, age, days = max(growing, key=lambda g: g[1] / g[2])
        ui.html(f'<div class="ab-stat" style="margin-top:12px"><div class="k">Menuju panen terdekat</div>'
                f'<b>{escape(p.nickname)}</b> <span style="float:right;font-weight:800;color:#1e9e55">'
                f'{age / days:.0%}</span><br><small style="color:#5b6b60">hari {age} dari {days}</small>'
                f'{ui.bar(age / days)}</div>')
    st.write("")
    st.page_link("pages/4_Tanya_Master.py", label="Tanya Master", icon="💬", use_container_width=True)
    st.page_link("pages/3_Cek_Foto.py", label="Cek Foto", icon="📷", use_container_width=True)

mix, water, act = st.columns([1, 1.3, 1.2], gap="medium")
with mix, st.container(border=True):
    st.markdown("### Campuran Tanaman")
    st.caption(f"{len(plants)} tanaman menurut jenis")
    counts = {}
    for p in plants:
        g = GROUPS.get(info[p.id].group, "Lainnya") if info[p.id] else "Lainnya"
        counts[g] = counts.get(g, 0) + 1
    if not counts:
        st.caption("Belum ada tanaman di Kebunku.")
    for g, c in sorted(counts.items(), key=lambda x: -x[1]):
        ui.html(f'<div style="display:flex;font-size:.85rem"><span>{escape(g)} · {c} tanaman</span>'
                f'<b style="margin-left:auto">{c / len(plants):.0%}</b></div>{ui.bar(c / len(plants))}')

with water, st.container(border=True):
    st.markdown("### Pengingat siram")
    rows = [(p, watering_status(info[p.id], p, entries[p.id], today)) for p in plants if info[p.id]]
    if not rows:
        st.caption("Belum ada tanaman di Kebunku.")
    for p, s in sorted(rows, key=lambda r: -r[1].days_overdue)[:4]:  # yang paling mendesak saja
        (st.warning if s.days_overdue else st.info)(f"**{p.nickname}**: {s.message}")

with act, st.container(border=True):
    st.markdown("### Aktivitas Terbaru")
    st.caption("Catatan, siram, dan cek foto dari Kebunku")
    recent = sorted(((e, p) for p in plants for e in entries[p.id]), key=lambda x: (x[0].on, x[0].id), reverse=True)[:5]
    if not recent:
        st.caption("Belum ada catatan.")
    ui.html("".join(
        f'<div class="ab-row"><div class="ab-ico" style="background:#dcfce7">{escape(ENTRY_KINDS[e.kind][:2].upper())}'
        f'</div><div><b>{escape(ENTRY_KINDS[e.kind])} · {escape(p.nickname)}</b>'
        f'<small>{escape(e.note or "—")}</small></div><span class="t">{format_date(e.on)}</span></div>'
        for e, p in recent))

with st.container(border=True):
    st.markdown("**Fitur AirBloom**")
    c = st.columns(5)
    c[0].page_link("pages/0_Saran_Tanaman.py", label="Cari tanaman cocok", icon="✨")
    c[1].page_link("pages/1_Katalog.py", label="Jelajahi katalog", icon="📚")
    c[2].page_link("pages/2_Kebunku.py", label="Buka Kebunku", icon="🪴")
    c[3].page_link("pages/3_Cek_Foto.py", label="Cek foto daun", icon="📷")
    c[4].page_link("pages/4_Tanya_Master.py", label="Tanya master", icon="💬")
