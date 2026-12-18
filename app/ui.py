"""Tampilan bersama semua halaman, mengikuti desain Figma: latar hijau lembut, kartu kaca, bilah atas."""
from datetime import date
from html import escape

import streamlit as st

import state  # noqa: F401  (menambahkan folder proyek ke sys.path)
from kebun3d import kebun3d

from airbloom.garden3d import load_layout, scene_tiles, update_layout

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root { --hijau: #1e9e55; --hijau-tua: #14532d; --tinta: #14301f; --abu: #5b6b60; --kaca: rgba(255,255,255,.62); }
.stApp, .stApp *:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) { font-family: 'Plus Jakarta Sans', system-ui, sans-serif; }
.stApp {
  background:
    radial-gradient(1100px 700px at 8% 0%, #dcefd2 0%, transparent 60%),
    radial-gradient(900px 700px at 100% 20%, #e6f3dc 0%, transparent 55%),
    radial-gradient(900px 600px at 50% 100%, #d4ead0 0%, transparent 60%),
    #eef5ea;
  color: var(--tinta);
}
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1440px; }
h1, h2, h3, h4 { color: var(--tinta); font-weight: 700; letter-spacing: -.01em; }
h1 { font-size: 1.7rem !important; }
h3 { font-size: 1.15rem !important; }
p, li, label { color: var(--tinta); }
[data-testid="stCaptionContainer"], .stCaption { color: var(--abu) !important; }

/* kartu kaca: st.container(border=True) */
[data-testid="stVerticalBlockBorderWrapper"], div[data-testid="stVerticalBlock"][class*="border"] {
  background: var(--kaca); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
  border: 1px solid rgba(255,255,255,.85) !important; border-radius: 22px !important;
  box-shadow: 0 10px 30px rgba(31, 77, 44, .08);
}

/* bilah samping */
section[data-testid="stSidebar"] { width: 210px !important; min-width: 210px !important; background: rgba(255,255,255,.55); backdrop-filter: blur(14px); border-right: 1px solid rgba(255,255,255,.8); }
section[data-testid="stSidebar"] a { border-radius: 12px; font-weight: 600; }
section[data-testid="stSidebar"] a[aria-current="page"] { background: var(--hijau) !important; }
section[data-testid="stSidebar"] a[aria-current="page"] span { color: #fff !important; }

/* tombol */
.stButton > button, .stFormSubmitButton > button, [data-testid="stPageLink"] a {
  border-radius: 12px; font-weight: 600; border: 1px solid rgba(30,158,85,.25); background: #fff; color: var(--hijau-tua);
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"] {
  background: var(--hijau); border-color: var(--hijau); color: #fff;
}
.stButton > button:hover { border-color: var(--hijau); color: var(--hijau); }
.stButton > button[kind="primary"]:hover { background: #18874a; color: #fff; }
[data-testid="stPageLink"] a { padding: .45rem .8rem; background: rgba(255,255,255,.75); }
[data-testid="stPageLink"] a:hover { background: #fff; }

/* isian */
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="base-input"] {
  border-radius: 12px !important; background: #fff !important;
}
[data-testid="stFileUploaderDropzone"] { border-radius: 14px; background: rgba(255,255,255,.7); }
[data-testid="stAlert"] { border-radius: 14px; }
[data-testid="stExpander"] details { border-radius: 14px; background: rgba(255,255,255,.55); }
[data-testid="stChatMessage"] { background: rgba(255,255,255,.8); border-radius: 18px; }

/* komponen buatan sendiri */
.ab-top { display: flex; align-items: center; gap: 14px; padding: 10px 16px; margin-bottom: 14px;
  background: var(--kaca); backdrop-filter: blur(14px); border: 1px solid rgba(255,255,255,.85);
  border-radius: 20px; box-shadow: 0 10px 30px rgba(31,77,44,.08); }
.ab-logo { width: 36px; height: 36px; border-radius: 11px; background: var(--hijau); display: grid; place-items: center; color: #fff; font-size: 19px; }
.ab-brand { font-weight: 800; font-size: 1.2rem; color: var(--tinta); }
.ab-sep { width: 1px; height: 20px; background: rgba(20,48,31,.2); }
.ab-page { color: var(--abu); font-size: .9rem; }
.ab-sp { flex: 1; }
.ab-garden { display: flex; align-items: center; gap: 10px; }
.ab-avatar { width: 36px; height: 36px; border-radius: 50%; background: var(--hijau-tua); color: #fff; display: grid; place-items: center; font-weight: 700; font-size: .8rem; }
.ab-garden b { display: block; font-size: .9rem; color: var(--tinta); }
.ab-garden small { color: var(--abu); font-size: .75rem; }
.ab-stat { background: rgba(255,255,255,.8); border-radius: 16px; padding: 10px 12px; height: 100%; margin-bottom: 8px; }
.ab-stat .k { color: var(--abu); font-size: .75rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ab-stat .v { font-size: 1.45rem; white-space: nowrap; font-weight: 800; color: var(--tinta); line-height: 1.2; }
.ab-stat .v small { font-size: .8rem; font-weight: 500; color: var(--abu); margin-left: 4px; }
.ab-pill { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: .72rem; font-weight: 700; }
.ab-pill.ok { background: #d9f99d; color: #3f6212; } .ab-pill.warn { background: #ffedd5; color: #c2410c; }
.ab-pill.info { background: #dcfce7; color: #166534; } .ab-pill.mute { background: #eef2ee; color: #5b6b60; }
.ab-bar { height: 8px; border-radius: 99px; background: #e3ebe3; overflow: hidden; margin: 4px 0 10px; }
.ab-bar > div { height: 100%; border-radius: 99px; background: var(--hijau); }
.ab-bar.warn > div { background: #e8920c; }
.ab-row { display: flex; align-items: center; gap: 12px; padding: 8px 0; border-bottom: 1px solid rgba(20,48,31,.06); }
.ab-row:last-child { border-bottom: 0; }
.ab-ico { width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; font-size: .75rem; font-weight: 800; flex: none; }
.ab-row b { font-size: .9rem; } .ab-row small { color: var(--abu); display: block; font-size: .78rem; }
.ab-row .t { margin-left: auto; color: var(--abu); font-size: .75rem; white-space: nowrap; }
.ab-num { width: 24px; height: 24px; border-radius: 50%; background: #dcfce7; color: var(--hijau-tua); display: inline-grid; place-items: center; font-size: .75rem; font-weight: 700; margin-right: 8px; flex: none; }
.ab-steps { display: flex; gap: 10px; align-items: center; justify-content: flex-end; font-size: .82rem; color: var(--abu); }
.ab-steps .s { display: flex; align-items: center; gap: 6px; }
.ab-steps .d { width: 22px; height: 22px; border-radius: 50%; display: grid; place-items: center; background: #e3ebe3; font-size: .7rem; font-weight: 700; }
.ab-steps .s.on .d { background: var(--hijau); color: #fff; } .ab-steps .s.on { color: var(--tinta); font-weight: 600; }
.ab-steps .ln { width: 28px; height: 2px; background: #cfe3cf; }
</style>
"""

ICONS = {"haus": "💧", "siap_panen": "🧺", "perlu_dicek": "⚠️", "sehat": "🌱"}
STATUS_TEXT = {"haus": "Perlu disiram", "siap_panen": "Siap panen", "perlu_dicek": "Perlu dicek", "sehat": "Sehat"}


def page(label: str, title: str = "AirBloom") -> None:
    """Pengaturan halaman, gaya, dan bilah atas. Dipanggil paling awal di setiap halaman."""
    st.set_page_config(page_title=title, page_icon="🌱", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    from state import get_store  # impor di sini: state memerlukan path proyek yang diatur halaman
    plants = get_store().list_plants()
    st.markdown(
        f"""<div class="ab-top"><div class="ab-logo">🌿</div><span class="ab-brand">AirBloom</span>
        <span class="ab-sep"></span><span class="ab-page">{escape(label)}</span><span class="ab-sp"></span>
        <div class="ab-garden"><div class="ab-avatar">KB</div><div><b>Kebunku</b>
        <small>{len(plants)} tanaman</small></div></div></div>""",
        unsafe_allow_html=True)


def html(markup: str) -> None:
    st.markdown(markup, unsafe_allow_html=True)


def bar(fraction: float, warn: bool = False) -> str:
    return f'<div class="ab-bar{" warn" if warn else ""}"><div style="width:{max(0, min(1, fraction)) * 100:.0f}%"></div></div>'


def stat(key: str, value, unit: str = "", pill: str = "", kind: str = "info") -> str:
    p = f'<span class="ab-pill {kind}">{escape(pill)}</span>' if pill else ""
    return (f'<div class="ab-stat"><div class="k">{escape(key)}</div>'
            f'<div class="v">{escape(str(value))}<small>{escape(unit)}</small></div>{p}</div>')


def garden(store, catalog, plants, entries: dict, selected: int | None, focus: list[str] | None = None,
           key: str = "kebun3d") -> dict | None:
    """Kebun 3D yang sama di semua halaman. Perubahan tata letak langsung disimpan; kejadian lain dikembalikan."""
    ids = [p.id for p in plants]
    ev = kebun3d(scene_tiles([(p, catalog.get(p.plant_id), entries[p.id]) for p in plants], date.today()),
                 selected=selected, layout=load_layout(store.root, ids), focus=focus, key=key)
    seen = f"_klik_t_{key}"
    if not ev or ev.get("t") == st.session_state.get(seen):
        return None
    st.session_state[seen] = ev["t"]
    if ev.get("type") == "atur":
        update_layout(store.root, ev.get("layout"), ids)
        st.rerun()  # ganti tema mengisi hiasan template; kebun perlu digambar ulang
    return ev
