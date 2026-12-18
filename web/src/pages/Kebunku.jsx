import { useEffect, useState } from "react";
import { Camera, Droplets, LayoutGrid, MessageCircle, NotebookPen, Plus, Scissors, Shovel, Sprout, Trash2, Wheat, Box } from "lucide-react";
import { api } from "../api.js";
import Garden3D from "../Garden3D.jsx";
import { ago, FAMILY, fmtDate, go, isoToday, PlantArt, STATUS, StatusPill } from "../ui.jsx";

const FILTERS = ["Semua", "Sayur", "Bumbu", "Buah", "Hias"];
const KIND_ICON = { siram: [Droplets, "#e0efff", "#1e5fa3"], cek_foto: [Camera, "#fff1dc", "#b45309"], panen: [Wheat, "#eaf8c9", "#4d7c0f"],
  pangkas: [Scissors, "#f1ecfb", "#6941c6"], foto: [Camera, "#e3f7e9", "#166534"], pupuk: [Sprout, "#eaf8c9", "#3f6212"],
  pindah_pot: [Shovel, "#f6ede3", "#8a5a2b"], catatan: [NotebookPen, "#eef2ee", "#5d6f63"] };

export default function Kebunku({ garden, params, reload, notify }) {
  const { plants, today } = garden;
  const [view, setView] = useState("taman");
  const [filter, setFilter] = useState("Semua");
  const [picked, setPicked] = useState(params.id ? Number(params.id) : plants[0]?.id);
  const sel = plants.find((p) => p.id === picked) || plants[0];
  const shown = plants.filter((p) => filter === "Semua" || (FAMILY[p.plant?.group] || "Bumbu") === filter);
  const count = (s) => plants.filter((p) => p.status === s).length;
  const nextWater = plants.map((p) => p.watering?.next_on).filter((d) => d && d > today).sort()[0];

  const onGarden = (ev) => {
    if (ev.type === "pilih") setPicked(ev.id);
    else if (ev.type === "kosong") notify("Bedeng ini masih kosong. Tambahkan tanaman dari Katalog.");
    else if (ev.type === "atur") api.saveLayout(ev.layout).then(reload).catch((e) => notify(e.message));
  };

  return (
    <div className="page">
      <div className="head glass">
        <div><h1>Kebunku <span className="muted" style={{ fontWeight: 600, fontSize: 18 }}>· {plants.length} tanaman</span></h1>
          <p>Ketuk tanaman di kebun untuk melihat riwayatnya. Mode Atur untuk memindah, menghias, dan memperluas lahan.</p></div>
        <div className="grow" />
        <button className="btn primary" onClick={() => go("/katalog")}><Plus size={17} />Tambah dari Katalog</button>
      </div>

      {plants.length === 0 ? (
        <div className="glass panel stack" style={{ alignItems: "center", textAlign: "center", padding: 48 }}>
          <Sprout size={44} color="#1e9e55" />
          <h2>Kebunmu masih kosong</h2>
          <p className="muted">Pilih tanaman dari Katalog, atau minta Saran Tanaman yang cocok dengan tempatmu.</p>
          <div className="row"><button className="btn primary" onClick={() => go("/katalog")}>Buka Katalog</button><button className="btn" onClick={() => go("/saran")}>Minta saran</button></div>
        </div>
      ) : (
        <div className="kebun">
          <div className="glass panel stack">
            <div className="between">
              <div><h2>Kebun Rumah</h2><p className="sub">{garden.layout.cols} × {garden.layout.rows} petak · tema {garden.layout.theme || "dasar"}</p></div>
              <div className="row">
              {view === "daftar" && <div className="seg lime">{FILTERS.map((f) => <button key={f} className={filter === f ? "on" : ""} onClick={() => setFilter(f)}>{f}</button>)}</div>}
              <div className="seg">
                <button className={view === "taman" ? "on" : ""} onClick={() => setView("taman")}><Box size={15} />Taman</button>
                <button className={view === "daftar" ? "on" : ""} onClick={() => setView("daftar")}><LayoutGrid size={15} />Daftar</button>
              </div>
              </div>
            </div>
            {view === "taman" ? (
              <div style={{ borderRadius: 18, overflow: "hidden" }}>
                <Garden3D tiles={garden.tiles} layout={garden.layout} selected={sel?.id ?? null} onEvent={onGarden} />
              </div>
            ) : (
              <div className="cards">
                {shown.map((p) => (
                  <div key={p.id} className={`pcard tile${p.id === sel?.id ? " on" : ""}`} onClick={() => setPicked(p.id)}>
                    <PlantArt plant={p.plant} cover={p.cover}><span className="badge"><StatusPill status={p.status} /></span></PlantArt>
                    <div className="body">
                      <h3>{p.nickname}</h3>
                      <p className="sub">{p.plant?.name} · hari ke-{p.age_days}</p>
                      <p className="sub" style={{ color: p.status === "haus" ? "#1e5fa3" : undefined }}><Droplets size={12} style={{ verticalAlign: -2 }} /> {p.watering?.message || "—"}</p>
                    </div>
                  </div>
                ))}
                {shown.length === 0 && <p className="sub">Tidak ada tanaman {filter.toLowerCase()} di kebunmu.</p>}
              </div>
            )}
            <div className="row" style={{ flexWrap: "wrap" }}>
              {Object.entries(STATUS).map(([k, s]) => count(k) > 0 && (
                <span key={k} className={`pill ${s.cls}`}><i className="dotc" style={{ background: s.color }} />{count(k)} {s.text.toLowerCase()}</span>
              ))}
              <span className="grow" style={{ flex: 1 }} />
              {nextWater && <span className="sub"><Droplets size={13} style={{ verticalAlign: -2 }} /> Siram berikutnya {fmtDate(nextWater)}</span>}
            </div>
          </div>
          {sel && <Detail key={sel.id} p={sel} today={today} reload={reload} notify={notify} onRemoved={() => setPicked(undefined)} />}
        </div>
      )}
    </div>
  );
}

function Detail({ p, today, reload, notify, onRemoved }) {
  const [kinds, setKinds] = useState({ catatan: "Catatan", siram: "Siram" });
  const [kind, setKind] = useState("siram");
  const [on, setOn] = useState(isoToday());
  const [note, setNote] = useState("");
  const [photo, setPhoto] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { api.meta().then((m) => setKinds(m.entry_kinds)).catch(() => {}); }, []);
  const checks = p.entries.filter((e) => e.kind === "cek_foto").length;

  const save = async (e) => {
    e.preventDefault();
    setBusy(true); setErr("");
    const f = new FormData();
    f.append("kind", kind); f.append("on", on); f.append("note", note);
    if (photo) f.append("photo", photo);
    try {
      await api.addEntry(p.id, f);
      setNote(""); setPhoto(null); e.target.reset();
      await reload();
      notify(`${kinds[kind]} untuk ${p.nickname} tersimpan.`);
    } catch (x) { setErr(x.message); }
    setBusy(false);
  };
  const remove = async () => {
    if (!confirm(`Hapus ${p.nickname} beserta semua catatannya dari Kebunku?`)) return;
    try { await api.removePlant(p.id); onRemoved(); await reload(); notify(`${p.nickname} dihapus dari Kebunku.`); } catch (x) { notify(x.message); }
  };

  return (
    <aside className="glass panel stack fade">
      <PlantArt plant={p.plant} cover={p.cover} size={72} style={{ height: 190 }}><span className="badge"><StatusPill status={p.status} /></span></PlantArt>
      <div className="between" style={{ alignItems: "flex-start" }}>
        <div><h2 style={{ fontSize: 22 }}>{p.nickname}</h2>
          <p className="sub"><i>{p.plant?.scientific}</i> · {p.plant?.group_label} · mulai {fmtDate(p.started_on, true)}</p></div>
        <button className="icon-btn" title="Hapus dari Kebunku" onClick={remove}><Trash2 size={17} color="#b42318" /></button>
      </div>
      <div className="stats3">
        <div className="tile"><b>{p.age_days}</b><small>hari umur</small></div>
        <div className="tile"><b>{p.entries.length}</b><small>catatan</small></div>
        <div className="tile"><b>{checks}</b><small>cek foto</small></div>
      </div>
      {p.watering && <div className={`note ${p.status === "haus" ? "info" : "plain"}`}><Droplets size={16} />{p.watering.message}</div>}
      <div className="grid2">
        <button className="btn" onClick={() => go("/cek-foto", { id: p.id })} disabled={!p.plant?.photo_check} title={p.plant?.photo_check ? "" : "Cek foto belum mendukung tanaman ini"}><Camera size={16} />Cek foto</button>
        <button className="btn" onClick={() => go("/tanya", { id: p.id })}><MessageCircle size={16} />Tanya Master</button>
      </div>

      <form className="tile stack" style={{ padding: 14, gap: 10 }} onSubmit={save}>
        <h3><NotebookPen size={16} style={{ verticalAlign: -3, marginRight: 6 }} />Tambah catatan</h3>
        <div className="kinds" role="radiogroup" aria-label="Jenis catatan">
          {Object.entries(kinds).map(([k, v]) => {
            const [Icon, bg, fg] = KIND_ICON[k] || KIND_ICON.catatan;
            return (
              <button type="button" key={k} role="radio" aria-checked={kind === k} className={`kind${kind === k ? " on" : ""}`} onClick={() => setKind(k)}>
                <span className="k-ic" style={{ background: kind === k ? fg : bg, color: kind === k ? "#fff" : fg }}><Icon size={16} /></span>{v}
              </button>
            );
          })}
        </div>
        <input className="input" type="date" value={on} max={today} onChange={(e) => setOn(e.target.value)} aria-label="Tanggal" />
        <textarea className="input" rows={2} style={{ minHeight: 60 }} value={note} maxLength={2000} onChange={(e) => setNote(e.target.value)} placeholder="Apa yang kamu lihat atau lakukan hari ini?" />
        <label className="drop"><input type="file" accept="image/*" onChange={(e) => setPhoto(e.target.files[0] || null)} /><Camera size={16} />{photo ? photo.name : "Tambah foto (opsional)"}</label>
        {err && <p className="err">{err}</p>}
        <button className="btn primary" disabled={busy}>{busy ? "Menyimpan…" : "Simpan catatan"}</button>
      </form>

      <div>
        <h3 style={{ marginBottom: 6 }}>Riwayat</h3>
        {p.entries.length === 0 && <p className="sub">Belum ada catatan.</p>}
        {p.entries.slice(0, 30).map((e) => {
          const [Icon, bg, fg] = KIND_ICON[e.kind] || [NotebookPen, "#eef2ee", "#5d6f63"];
          return (
            <div className="hist" key={e.id}>
              <div className="ic" style={{ background: bg, color: fg }}><Icon size={15} /></div>
              <div style={{ minWidth: 0 }}>
                <b>{e.kind_label}</b> <span className="sub">· {ago(e.on, today)}</span>
                {e.note && <small>{e.note}</small>}
                {e.photo && <a href={e.photo} target="_blank" rel="noreferrer"><img src={e.photo} alt={`Foto ${e.kind_label}`} loading="lazy" /></a>}
              </div>
            </div>
          );
        })}
      </div>
    </aside>
  );
}
