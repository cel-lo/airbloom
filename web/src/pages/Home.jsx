import { ArrowUpRight, Camera, Clock, Droplets, Eye, EyeOff, Heart, Sprout, TriangleAlert, Wheat } from "lucide-react";
import { Bar, daysBetween, Donut, FAMILY, fmtDate, fmtLong, Gauge, go, parseDate, pct, Sparkline, ago } from "../ui.jsx";

const FOCUS = [
  { key: "haus", label: "Siram", icon: Droplets },
  { key: "sehat", label: "Tumbuh", icon: Sprout },
  { key: "siap_panen", label: "Panen", icon: Wheat },
  { key: "perlu_dicek", label: "Penyakit", icon: TriangleAlert },
];
const FAMILY_COLOR = { Sayur: "#1e7a43", Bumbu: "#2fb15f", Hias: "#b5e35d", Buah: "#f0a24a" };
const KIND_LOOK = { siram: ["#e0efff", "#1e5fa3"], cek_foto: ["#fff1dc", "#b45309"], panen: ["#eaf8c9", "#4d7c0f"], catatan: ["#e3f7e9", "#166534"] };

export default function Home({ garden, focus, setFocus, names, setNames }) {
  const { plants, today } = garden;
  const all = plants.flatMap((p) => p.entries.map((e) => ({ ...e, plant: p })));
  const n = plants.length;

  // --- Ringkasan ---
  const thirsty = plants.filter((p) => p.status === "haus");
  const last7 = [...Array(7)].map((_, i) => all.filter((e) => e.kind === "siram" && daysBetween(e.on, today) === 6 - i).length);
  const wateredToday = new Set(all.filter((e) => e.kind === "siram" && e.on === today).map((e) => e.plant.id));
  const due = plants.filter((p) => wateredToday.has(p.id) || (p.watering && (p.watering.days_overdue > 0 || (p.watering.next_on && p.watering.next_on <= today))));
  const thisMonth = plants.filter((p) => p.started_on.slice(0, 7) === today.slice(0, 7)).length;
  const grown = [...Array(8)].map((_, i) => plants.filter((p) => daysBetween(p.started_on, today) >= (7 - i) * 7).length);
  const healthy = plants.filter((p) => p.status !== "perlu_dicek").length;
  const lastCheck = all.filter((e) => e.kind === "cek_foto").sort((a, b) => b.on.localeCompare(a.on) || b.id - a.id)[0];
  const growing = plants.filter((p) => p.plant?.days_to_harvest && p.age_days < p.plant.days_to_harvest)
    .sort((a, b) => b.age_days / b.plant.days_to_harvest - a.age_days / a.plant.days_to_harvest)[0];

  // --- Campuran tanaman ---
  const fam = {};
  plants.forEach((p) => { const f = FAMILY[p.plant?.group] || "Bumbu"; fam[f] = (fam[f] || 0) + 1; });
  const parts = Object.entries(fam).sort((a, b) => b[1] - a[1]).map(([name, value]) => ({ name, value, color: FAMILY_COLOR[name] }));

  // --- Perkiraan panen per minggu: 5 minggu lalu, minggu ini, 6 minggu ke depan ---
  const start = parseDate(today); start.setDate(start.getDate() - ((start.getDay() + 6) % 7)); // Senin minggu ini
  const weeks = [...Array(12)].map((_, k) => {
    const i = k - 5, from = new Date(start); from.setDate(from.getDate() + i * 7);
    const to = new Date(from); to.setDate(to.getDate() + 7);
    const inWeek = (d) => d >= from && d < to;
    const done = all.filter((e) => e.kind === "panen" && inWeek(parseDate(e.on))).length;
    const ready = i < 0 ? 0 : plants.filter((p) => {
      if (!p.plant?.days_to_harvest) return false;
      const r = parseDate(p.started_on); r.setDate(r.getDate() + p.plant.days_to_harvest);
      return inWeek(r) || (i === 0 && r < from && p.status === "siap_panen");
    }).length;
    return { i, from, value: i < 0 ? done : i === 0 ? done + ready : ready };
  });
  const top = Math.max(2, ...weeks.map((w) => w.value));

  const recent = all.sort((a, b) => b.on.localeCompare(a.on) || b.id - a.id).slice(0, 3);

  return (
    <div className="home">
      <div className="mapbar glass">
        <b>Peta Kebunku</b>
        {FOCUS.map((f) => (
          <button key={f.key} className={focus?.[0] === f.key ? "on" : ""} onClick={() => setFocus(focus?.[0] === f.key ? null : [f.key])}>
            <f.icon size={15} />{f.label}
          </button>
        ))}
        <i style={{ width: 1, height: 22, background: "rgba(20,48,31,.15)", margin: "0 2px" }} />
        <button onClick={() => setNames(!names)} title={names ? "Sembunyikan semua label" : "Tampilkan label"}>
          {names ? <EyeOff size={15} /> : <Eye size={15} />}{names ? "Sembunyikan label" : "Tampilkan label"}
        </button>
      </div>
      <p className="maphint">Seret kebun untuk memutar · seret di luar kebun untuk menggeser · gulir untuk zoom</p>

      <aside className="side glass fade">
        <div className="between">
          <div><h2 style={{ fontSize: 19, fontWeight: 700 }}>Ringkasan Kebun</h2><p className="sub">{fmtLong(parseDate(today))}</p></div>
          <button className="icon-btn" onClick={() => go("/kebunku")} aria-label="Buka Kebunku"><ArrowUpRight size={18} /></button>
        </div>
        <div className="grid2">
          <div className="tile kpi">
            <div className="k">Perlu disiram<Droplets size={15} /></div>
            <div className="v">{thirsty.length}<small>tanaman</small></div>
            <span className={`pill ${thirsty.length ? "warn" : "ok"}`} style={{ alignSelf: "flex-start" }}>{thirsty.length ? "Siram hari ini" : "Sesuai jadwal"}</span>
            <div style={{ marginTop: "auto" }}><Sparkline values={last7} color="#3a8fd6" /></div>
          </div>
          <div className="tile kpi">
            <div className="k">Jadwal siram<Clock size={15} /></div>
            <div className="v">{due.length}<small>tanaman</small></div>
            <span className="pill ok" style={{ alignSelf: "flex-start" }}>{wateredToday.size} selesai</span>
            <svg viewBox="0 0 140 30" height="30" style={{ marginTop: "auto" }}>
              {due.slice(0, 8).map((p, i) => {
                const x = 8 + i * 17, ok = wateredToday.has(p.id);
                return <g key={p.id}><line x1={x} x2={x} y1="12" y2="28" stroke={ok ? "#1e9e55" : "#c9d6cc"} strokeWidth="2.5" strokeLinecap="round" />
                  <circle cx={x} cy="8" r="4.5" fill={ok ? "#c8f06b" : "#fff"} stroke={ok ? "#1e9e55" : "#c9d6cc"} strokeWidth="2" /></g>;
              })}
            </svg>
          </div>
          <div className="tile kpi">
            <div className="k">Tanaman aktif<Sprout size={15} /></div>
            <div className="v">{n}<small>di {garden.layout.cols * garden.layout.rows} petak</small></div>
            <span className="pill ok" style={{ alignSelf: "flex-start" }}>+{thisMonth} bulan ini</span>
            <div style={{ marginTop: "auto" }}><Sparkline values={grown} /></div>
          </div>
          <div className="tile kpi">
            <div className="k">Kesehatan kebun<Heart size={15} /></div>
            <Gauge value={n ? healthy / n : 0} label={n ? pct(healthy / n) : "–"} />
            <small className="sub" style={{ textAlign: "center" }}>{healthy} dari {n} tanaman sehat</small>
          </div>
        </div>

        {lastCheck && (
          <div className="tile" style={{ padding: 14 }}>
            <div className="row" style={{ alignItems: "flex-start" }}>
              <div className="logo" style={{ background: "#fff1dc", color: "#e8890d", boxShadow: "none", width: 42, height: 42 }}><Camera size={20} /></div>
              <div style={{ minWidth: 0 }}>
                <p className="sub">Hasil Cek Foto · {ago(lastCheck.on, today)}</p>
                <b style={{ fontSize: 16 }}>{lastCheck.plant.nickname}</b>
                <p style={{ color: "#c2650a", fontSize: 13 }}>{lastCheck.note.replace(/^Cek foto:\s*/, "")}</p>
              </div>
            </div>
            <div className="grid2" style={{ marginTop: 12 }}>
              <button className="btn primary" onClick={() => go("/tanya", { id: lastCheck.plant.id })}>Tanya Master</button>
              <button className="btn" onClick={() => go("/kebunku", { id: lastCheck.plant.id })}>Lihat foto</button>
            </div>
          </div>
        )}

        {growing && (
          <div className="tile" style={{ padding: 14 }}>
            <div className="between" style={{ alignItems: "flex-start" }}>
              <div><p className="sub">Menuju panen terdekat</p><b style={{ fontSize: 16 }}>{growing.nickname}</b></div>
              <div style={{ textAlign: "right" }}>
                <b style={{ fontSize: 20, color: "#1e9e55" }}>{pct(growing.age_days / growing.plant.days_to_harvest)}</b>
                <p className="sub">hari {growing.age_days} dari {growing.plant.days_to_harvest}</p>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: 6, marginTop: 10 }}>
              {[...Array(5)].map((_, i) => {
                const f = growing.age_days / growing.plant.days_to_harvest * 5 - i;
                return <i key={i} style={{ height: 12, borderRadius: 6, background: f >= 1 ? "#1e9e55" : f > 0 ? "#c8f06b" : "#fff", border: "1px solid rgba(20,48,31,.08)" }} />;
              })}
            </div>
          </div>
        )}
      </aside>

      <section className="bottom">
        <div className="glass fade">
          <h3 style={{ fontSize: 16 }}>Campuran Tanaman</h3>
          <p className="sub">{n} tanaman menurut jenis</p>
          <div className="row" style={{ gap: 18, marginTop: 14, flex: 1 }}>
            <Donut parts={parts} total={n} label="tanaman" />
            <div className="stack" style={{ gap: 10 }}>
              {parts.map((p) => (
                <div key={p.name}>
                  <div className="row" style={{ gap: 6, fontSize: 12, color: "#5d6f63" }}><i className="dotc" style={{ background: p.color, borderRadius: 3 }} />{p.name} · {p.value} tanaman</div>
                  <b style={{ fontSize: 17, marginLeft: 14 }}>{pct(p.value / n)}</b>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="glass fade">
          <div className="between">
            <div><h3 style={{ fontSize: 16 }}>Perkiraan Panen</h3><p className="sub">tanaman per minggu · minggu ini disorot</p></div>
            <div className="legend"><span><i style={{ background: "#1e9e55" }} />Sudah dipanen</span><span><i style={{ background: "#c8f06b" }} />Minggu ini</span>
              <span><i style={{ background: "#fff", border: "1.5px dashed #9fb4a6" }} />Perkiraan</span></div>
          </div>
          <div style={{ flex: 1, display: "grid", gridTemplateColumns: "28px 1fr", gap: 6, marginTop: 10, minHeight: 0 }}>
            <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", fontSize: 11, color: "#5d6f63", paddingBottom: 22 }}>
              <span>{top}</span><span>{Math.round(top / 2)}</span><span>0</span>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(12, 1fr)", gap: 10, alignItems: "end", borderBottom: "1px solid rgba(20,48,31,.1)", position: "relative" }}>
              {weeks.map((w) => (
                <div key={w.i} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 6, height: "100%", justifyContent: "flex-end" }}>
                  {w.i === 0 && <span className="pill dark" style={{ height: 20, fontSize: 10.5 }}>{w.value} tanaman</span>}
                  <i title={`${fmtDate(w.from)}: ${w.value} tanaman`} style={{
                    width: "100%", maxWidth: 26, height: `${Math.max(4, (w.value / top) * 100)}%`, maxHeight: "calc(100% - 46px)", borderRadius: 8,
                    background: w.i < 0 ? "#1e9e55" : w.i === 0 ? "#c8f06b" : "rgba(255,255,255,.85)",
                    border: w.i > 0 ? "1.5px dashed #9fb4a6" : w.i === 0 ? "1.5px solid #1e9e55" : 0 }} />
                  <small style={{ fontSize: 10.5, color: w.i === 0 ? "#14301f" : "#5d6f63", fontWeight: w.i === 0 ? 700 : 500, whiteSpace: "nowrap", marginBottom: -20 }}>{fmtDate(w.from)}</small>
                </div>
              ))}
            </div>
          </div>
          <div style={{ height: 18 }} />
        </div>

        <div className="glass fade">
          <div className="between"><h3 style={{ fontSize: 16 }}>Aktivitas Terbaru</h3>
            <button className="btn ghost" style={{ height: 28, padding: 0, color: "#1e9e55" }} onClick={() => go("/kebunku")}>Lihat semua</button></div>
          <p className="sub">Dari catatan, cek foto, dan pengingat siram</p>
          <div style={{ marginTop: 8 }}>
            {recent.length === 0 && <p className="sub" style={{ marginTop: 20 }}>Belum ada catatan di Kebunku.</p>}
            {recent.map((e) => {
              const [bg, fg] = KIND_LOOK[e.kind] || ["#eef2ee", "#5d6f63"];
              return (
                <div className="act" key={e.id}>
                  <div className="ic" style={{ background: bg, color: fg }}>{e.kind_label.slice(0, 2).toUpperCase()}</div>
                  <div><b>{e.kind_label} · {e.plant.nickname}</b><small>{e.note || "Tanpa catatan"}</small></div>
                  <span className="when">{ago(e.on, today)}</span>
                </div>
              );
            })}
          </div>
        </div>
      </section>
    </div>
  );
}
