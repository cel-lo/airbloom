import { useCallback, useEffect, useMemo, useState } from "react";
import { Bell, BookOpen, Camera, Droplets, Home as HomeIcon, Leaf, MessageCircle, Search, Sparkles, Sprout } from "lucide-react";
import { api } from "./api.js";
import Garden3D from "./Garden3D.jsx";
import { fmtLong, go, STATUS } from "./ui.jsx";
import Home from "./pages/Home.jsx";
import Kebunku from "./pages/Kebunku.jsx";
import CekFoto from "./pages/CekFoto.jsx";
import Tanya from "./pages/Tanya.jsx";
import Saran from "./pages/Saran.jsx";
import Katalog from "./pages/Katalog.jsx";

const PAGES = [
  { path: "/", name: "Dashboard Kebun", icon: HomeIcon, el: Home },
  { path: "/kebunku", name: "Kebunku", icon: Sprout, el: Kebunku },
  { path: "/cek-foto", name: "Cek Foto", icon: Camera, el: CekFoto },
  { path: "/tanya", name: "Tanya Master", icon: MessageCircle, el: Tanya },
  { path: "/saran", name: "Saran Tanaman", icon: Sparkles, el: Saran },
  { path: "/katalog", name: "Katalog", icon: BookOpen, el: Katalog },
];

function readHash() {
  const [path, query = ""] = (location.hash.slice(1) || "/").split("?");
  return { path, params: Object.fromEntries(new URLSearchParams(query)) };
}

export default function App() {
  const [route, setRoute] = useState(readHash);
  const [garden, setGarden] = useState(null);
  const [catalog, setCatalog] = useState([]);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [focus, setFocus] = useState(null);
  const [names, setNames] = useState(() => localStorage.getItem("ab-label") !== "off");
  const [size, setSize] = useState({ w: innerWidth, h: innerHeight });

  useEffect(() => {
    const on = () => setRoute(readHash());
    const rs = () => setSize({ w: innerWidth, h: innerHeight });
    addEventListener("hashchange", on); addEventListener("resize", rs);
    return () => { removeEventListener("hashchange", on); removeEventListener("resize", rs); };
  }, []);

  const reload = useCallback(() => api.garden().then((g) => { setGarden(g); setError(""); }).catch((e) => setError(e.message)), []);
  useEffect(() => { reload(); api.catalog().then(setCatalog).catch(() => {}); }, [reload]);

  const notify = useCallback((msg) => { setToast(msg); setTimeout(() => setToast(""), 3200); }, []);
  const page = PAGES.find((p) => p.path === route.path) || PAGES[0];
  const home = page.path === "/";

  const onGarden = useCallback((ev) => {
    if (ev.type === "pilih") go("/kebunku", { id: ev.id });
    else if (ev.type === "kosong") notify("Bedeng ini masih kosong. Tambahkan tanaman dari Katalog.");
    else if (ev.type === "atur") api.saveLayout(ev.layout).then(reload).catch((e) => notify(e.message));
  }, [reload, notify]);

  // Kebun dipusatkan di ruang kosong antara panel-panel beranda (lihat .home di styles.css)
  const inset = size.w > 1180 ? { left: 100, top: 150, right: 390, bottom: 300 } : { left: 100, top: 150, right: 20, bottom: 20 };
  const Page = page.el;

  return (
    <>
      <div className={`bg${home ? "" : " blur"}`}>
        {garden && (
          <Garden3D full tiles={garden.tiles} layout={garden.layout} time="siang" bar={false} labels={home && names ? "all" : "none"}
            focus={home ? focus : null} inset={home ? inset : { left: 0, top: 0, right: 0, bottom: 0 }} onEvent={home ? onGarden : undefined} />
        )}
        <div className="haze" />
      </div>
      <TopBar page={page} garden={garden} catalog={catalog} />
      <nav className="rail glass">
        {PAGES.map((p) => (
          <a key={p.path} href={`#${p.path}`} className={p === page ? "on" : ""} aria-label={p.name}>
            <p.icon size={20} /><span className="tipname">{p.name}</span>
          </a>
        ))}
      </nav>
      {error ? (
        <div className="page"><div className="glass panel stack"><h2>AirBloom belum bisa dimuat</h2><p className="err">{error}</p>
          <p className="muted">Jalankan API dulu: <code>.venv\Scripts\python -m uvicorn api.main:app --port 8000</code></p>
          <button className="btn primary" onClick={reload}>Coba lagi</button></div></div>
      ) : garden ? (
        <Page key={page.path} garden={garden} catalog={catalog} params={route.params} reload={reload} notify={notify}
          focus={focus} setFocus={setFocus}
          names={names} setNames={(v) => { setNames(v); localStorage.setItem("ab-label", v ? "on" : "off"); }} />
      ) : null}
      {toast && <div className="toast">{toast}</div>}
    </>
  );
}

function TopBar({ page, garden, catalog }) {
  const [q, setQ] = useState("");
  const [bell, setBell] = useState(false);
  const plants = garden?.plants || [];
  const alerts = plants.filter((p) => p.status === "haus" || p.status === "perlu_dicek");
  const thirsty = plants.filter((p) => p.status === "haus").length;
  const beds = garden ? garden.layout.cols * garden.layout.rows : 0;
  const hits = useMemo(() => {
    const n = q.trim().toLowerCase();
    if (!n) return [];
    const mine = plants.filter((p) => (p.nickname + " " + (p.plant?.name || "")).toLowerCase().includes(n))
      .map((p) => ({ key: "g" + p.id, name: p.nickname, kind: "Kebunku", go: () => go("/kebunku", { id: p.id }) }));
    const cat = catalog.filter((p) => (p.name + " " + p.scientific).toLowerCase().includes(n))
      .map((p) => ({ key: "c" + p.id, name: p.name, kind: "Katalog", go: () => go("/katalog", { q: p.name }) }));
    return [...mine, ...cat].slice(0, 7);
  }, [q, plants, catalog]);

  return (
    <header className="topbar glass">
      <div className="brand"><div className="logo"><Leaf size={20} /></div><b>AirBloom</b><i className="sep" /><span>{page.name}</span></div>
      <form className="search" onSubmit={(e) => { e.preventDefault(); hits[0]?.go(); setQ(""); }}>
        <Search size={18} />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari tanaman di kebun atau katalog…" />
        {hits.length > 0 && (
          <div className="results glass">
            {hits.map((h) => <button type="button" key={h.key} onClick={() => { h.go(); setQ(""); }}>{h.name}<small>{h.kind}</small></button>)}
          </div>
        )}
      </form>
      <div className="top-right">
        <div className="chip-info"><Droplets size={17} color="#3a8fd6" />{thirsty ? `${thirsty} perlu disiram` : "Siram sesuai jadwal"}
          <span>· {fmtLong(new Date())}</span></div>
        <div style={{ position: "relative" }}>
          <button className="icon-btn" onClick={() => setBell(!bell)} aria-label="Pengingat"><Bell size={18} />{alerts.length > 0 && <i className="dot" />}</button>
          {bell && (
            <div className="popover glass fade">
              <h4>Pengingat</h4>
              {alerts.length === 0 && <p className="sub" style={{ margin: "0 8px 8px" }}>Semua tanaman aman hari ini.</p>}
              {alerts.map((p) => (
                <div key={p.id} className="act" style={{ padding: "8px", cursor: "pointer" }} onClick={() => { setBell(false); go("/kebunku", { id: p.id }); }}>
                  <div className="ic" style={{ background: p.status === "haus" ? "#e0efff" : "#fff1dc" }}>{p.status === "haus" ? "💧" : "⚠️"}</div>
                  <div><b>{p.nickname}</b><small>{p.status === "haus" ? p.watering?.message : STATUS.perlu_dicek.text}</small></div>
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="who"><div className="avatar">KB</div><div><b>Kebunku</b><small>{plants.length} tanaman · {beds} petak</small></div></div>
      </div>
    </header>
  );
}
