import { useEffect, useState } from "react";
import { BookOpen, Camera, Clock, Plus, Search, X } from "lucide-react";
import { api } from "../api.js";
import { PlantArt } from "../ui.jsx";

const LEVEL = { 1: ["Mudah", "ok"], 2: ["Sedang", "blue"], 3: ["Perlu telaten", "warn"] };

export default function Katalog({ params, reload, notify }) {
  const [meta, setMeta] = useState(null);
  const [q, setQ] = useState(params.q || "");
  const [group, setGroup] = useState("");
  const [location, setLocation] = useState("");
  const [light, setLight] = useState("");
  const [list, setList] = useState(null);
  const [open, setOpen] = useState(null);
  const [added, setAdded] = useState({});
  useEffect(() => { api.meta().then(setMeta).catch(() => {}); }, []);
  useEffect(() => {
    const t = setTimeout(() => api.catalog({ q, group, location, light }).then(setList).catch((e) => notify(e.message)), 200);
    return () => clearTimeout(t);
  }, [q, group, location, light, notify]);

  const add = async (p) => {
    try { await api.addPlant(p.id, p.name); setAdded({ ...added, [p.id]: true }); await reload(); notify(`${p.name} masuk ke Kebunku.`); } catch (x) { notify(x.message); }
  };

  return (
    <div className="page">
      <div className="head glass">
        <div><h1>Katalog Tanaman</h1><p>{list ? `${list.length} tanaman` : "Memuat…"} · panduan perawatan dengan sumber</p></div>
        <div className="grow" />
        <div className="search" style={{ margin: 0, maxWidth: 300, display: "block" }}><Search size={18} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari nama atau nama latin…" /></div>
        {meta && <>
          <select className="input" style={{ width: 170 }} value={location} onChange={(e) => setLocation(e.target.value)} aria-label="Tempat"><option value="">Semua tempat</option>{Object.entries(meta.locations).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          <select className="input" style={{ width: 170 }} value={light} onChange={(e) => setLight(e.target.value)} aria-label="Cahaya"><option value="">Semua cahaya</option>{Object.entries(meta.lights).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
        </>}
      </div>
      {meta && (
        <div className="seg lime glass" style={{ alignSelf: "flex-start", padding: 6 }}>
          <button className={group === "" ? "on" : ""} onClick={() => setGroup("")}>Semua</button>
          {Object.entries(meta.groups).map(([k, v]) => <button key={k} className={group === k ? "on" : ""} onClick={() => setGroup(k)}>{v}</button>)}
        </div>
      )}
      <div className="katalog">
        {list?.map((p) => (
          <div key={p.id} className="glass kcard fade">
            <PlantArt plant={p} size={60}>{p.photo_check && <span className="badge pill mute"><Camera size={12} />Bisa cek foto</span>}</PlantArt>
            <div style={{ padding: "0 4px" }}>
              <h3 style={{ fontSize: 17 }}>{p.name}</h3>
              <p className="sub"><i>{p.scientific}</i> · {p.group_label}</p>
            </div>
            <div className="tags" style={{ padding: "0 4px" }}>
              {LEVEL[p.difficulty] && <span className={`pill ${LEVEL[p.difficulty][1]}`}>{LEVEL[p.difficulty][0]}</span>}
              {p.days_to_harvest && <span className="pill mute"><Clock size={12} />{p.days_to_harvest} hari panen</span>}
              {p.lights.map((l) => <span key={l} className="pill mute">{l}</span>)}
            </div>
            <div className="grid2" style={{ marginTop: "auto" }}>
              <button className="btn" onClick={() => setOpen(p)}><BookOpen size={16} />Panduan</button>
              <button className="btn primary" onClick={() => add(p)} disabled={added[p.id]}><Plus size={16} />{added[p.id] ? "Ditambah" : "Tambah"}</button>
            </div>
          </div>
        ))}
        {list?.length === 0 && <div className="glass panel"><p className="muted">Tidak ada tanaman yang cocok dengan pencarian ini.</p></div>}
      </div>
      {open && <Guide plant={open} onClose={() => setOpen(null)} />}
    </div>
  );
}

function Guide({ plant, onClose }) {
  const [sections, setSections] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.guide(plant.id).then(setSections).catch((e) => setErr(e.message)); }, [plant.id]);
  useEffect(() => { const esc = (e) => e.key === "Escape" && onClose(); addEventListener("keydown", esc); return () => removeEventListener("keydown", esc); }, [onClose]);
  return (
    <div className="modal" onClick={onClose}>
      <div className="glass guide" onClick={(e) => e.stopPropagation()} role="dialog" aria-label={`Panduan ${plant.name}`}>
        <div className="between"><div><h2 style={{ fontSize: 24 }}>{plant.name}</h2><p className="sub"><i>{plant.scientific}</i> · {plant.group_label}</p></div>
          <button className="icon-btn" onClick={onClose} aria-label="Tutup"><X size={18} /></button></div>
        {err && <p className="err">{err}</p>}
        {!sections && !err && <p className="sub" style={{ marginTop: 16 }}>Memuat panduan…</p>}
        {sections?.map((s) => (
          <section key={s.title}>
            <h3>{s.title}</h3><p>{s.text}</p>
            {s.sources.length > 0 && <div className="srcs">{s.sources.map((x) => <a key={x.url} href={x.url} target="_blank" rel="noreferrer">{x.title}</a>)}</div>}
          </section>
        ))}
      </div>
    </div>
  );
}
