import { useEffect, useState } from "react";
import { Loader2, Lock, Plus, Search, Sparkles, Wand2 } from "lucide-react";
import { api } from "../api.js";
import { Bar, PlantArt } from "../ui.jsx";

const ANY = "";
const CHOICES = {
  time: ["Waktu luang untuk merawat", { [ANY]: "Tidak masalah", sedikit: "Sedikit (sering sibuk)", sedang: "Sedang", banyak: "Banyak" }],
  goal: ["Tujuan", { [ANY]: "Tidak masalah", pangan: "Untuk dimakan", hias: "Tanaman hias", keduanya: "Keduanya" }],
  hot: ["Tempatnya panas?", { [ANY]: "Tidak masalah", true: "Ya, panas", false: "Tidak" }],
  quick_harvest: ["Ingin cepat panen?", { [ANY]: "Tidak masalah", true: "Ya", false: "Tidak" }],
};
const STORIES = [
  "Aku ngekos, cuma ada balkon kecil yang panas kena matahari siang. Sering pergi, pengen sayur buat masak.",
  "Rumah ada halaman tanah tapi agak teduh. Pengen tanaman hias yang gampang.",
  "Mau tanam di dalam kamar dekat jendela, nggak kena matahari langsung.",
];
const toForm = (c) => Object.fromEntries(Object.entries(c).map(([k, v]) => [k, v === null || v === undefined ? ANY : String(v)]));
const fromForm = (f) => Object.fromEntries(Object.entries(f).map(([k, v]) => [k, v === ANY ? null : v === "true" ? true : v === "false" ? false : v]));

export default function Saran({ reload, notify }) {
  const [meta, setMeta] = useState(null);
  const [story, setStory] = useState("");
  const [form, setForm] = useState({ location: ANY, light: ANY, time: ANY, goal: ANY, hot: ANY, quick_harvest: ANY });
  const [fromStory, setFromStory] = useState([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState("");
  const [res, setRes] = useState(null);
  const [err, setErr] = useState("");
  const [added, setAdded] = useState({});
  useEffect(() => { api.meta().then(setMeta).catch((e) => setErr(e.message)); }, []);
  const choices = meta ? {
    location: ["Tempat menanam", { [ANY]: "Pilih dulu…", ...meta.locations }],
    light: ["Cahaya di tempat itu", { [ANY]: "Pilih dulu…", ...meta.lights }], ...CHOICES } : null;

  const read = async () => {
    setBusy("baca"); setErr(""); setNote("");
    try {
      const r = await api.criteria(story);
      const got = Object.entries(r.criteria).filter(([, v]) => v !== null);
      setForm(toForm(r.criteria));
      setFromStory(got.map(([k]) => k));
      setNote(r.simple ? "Asisten sedang tidak tersedia, ceritamu dibaca dengan cara sederhana. Periksa lagi pilihannya." : got.length ? "Periksa lagi pilihan di bawah sebelum mencari." : "Belum ada yang bisa dibaca dari ceritamu. Isi pilihannya langsung, ya.");
    } catch (x) { setErr(x.message); }
    setBusy("");
  };
  const find = async () => {
    setBusy("cari"); setErr("");
    try { setRes(await api.recommend(fromForm(form))); } catch (x) { setErr(x.message); }
    setBusy("");
  };
  const add = async (p) => {
    try { await api.addPlant(p.id, p.name); setAdded({ ...added, [p.id]: true }); await reload(); notify(`${p.name} masuk ke Kebunku.`); } catch (x) { notify(x.message); }
  };
  const top = Math.max(...(res?.items || []).map((s) => s.score), 1e-9);

  return (
    <div className="page">
      <div className="saran">
        <div className="glass panel stack">
          <div><h2 style={{ fontSize: 22 }}>Cari tanaman yang cocok</h2><p className="sub">Ceritakan tempat dan kebiasaanmu, atau langsung isi pilihan di bawah.</p></div>
          <textarea className="input" rows={4} value={story} maxLength={2000} onChange={(e) => setStory(e.target.value)} placeholder="contoh: kos, balkon panas siang, sering pergi, pengen sayur" />
          <button className="btn lime" onClick={read} disabled={!story.trim() || !!busy}>{busy === "baca" ? <Loader2 size={16} className="spin" /> : <Wand2 size={16} />}Isi dari cerita</button>
          <p className="sub row" style={{ gap: 6 }}><Lock size={12} />Ceritamu hanya dipakai untuk mengisi pilihan, tidak disimpan.</p>
          {note && <div className="note info">{note}</div>}
          {choices && (
            <div className="grid2">
              {Object.entries(choices).map(([k, [label, opts]]) => (
                <label key={k} className="field"><span>{label}{(k === "location" || k === "light") && <b style={{ color: "#c2650a" }}> *</b>}</span>
                  <select className={`input${fromStory.includes(k) ? " filled" : ""}`} value={form[k]} onChange={(e) => { setForm({ ...form, [k]: e.target.value }); setFromStory(fromStory.filter((x) => x !== k)); }}>
                    {Object.entries(opts).map(([v, t]) => <option key={v} value={v}>{t}</option>)}
                  </select>
                </label>
              ))}
            </div>
          )}
          <div className="stack" style={{ gap: 8 }}>
            <p className="cap">Coba cerita lain</p>
            {STORIES.map((s) => <button key={s} className="example" onClick={() => setStory(s)}>{s}</button>)}
          </div>
          <button className="btn primary big block" onClick={find} disabled={!!busy}>{busy === "cari" ? <Loader2 size={18} className="spin" /> : <Search size={18} />}Cari tanaman</button>
          {err && <p className="err">{err}</p>}
        </div>

        <div className="stack">
          {!res && (
            <div className="glass panel stack" style={{ alignItems: "center", textAlign: "center", padding: "70px 30px", color: "#5d6f63" }}>
              <Sparkles size={40} color="#1e9e55" /><h2 style={{ color: "#14301f" }}>Hasilnya muncul di sini</h2>
              <p>Isi pilihan di kiri lalu tekan <b>Cari tanaman</b>. Tanaman diurutkan dari yang paling cocok, lengkap dengan alasannya.</p>
            </div>
          )}
          {res?.missing?.length > 0 && <div className="glass panel"><div className="note warn">Aku belum tahu {res.missing.join(" dan ")}-nya. Pilih dulu di kiri, ya.</div></div>}
          {res && !res.missing.length && (
            <>
              <div className="glass head"><div><h1 style={{ fontSize: 20 }}>{res.items.length} tanaman cocok untukmu</h1><p>dari {res.total} tanaman di katalog · urutan dari skor kecocokan</p></div></div>
              {res.items.length < 5 && <div className="note info glass">{res.items.length ? `Hanya ${res.items.length} tanaman cocok.` : "Belum ada tanaman di katalog yang cocok."} Yang membatasi: {res.limiting.join("; ")}.</div>}
              {res.items.map((p, i) => (
                <div key={p.id} className={`glass rec fade${i === 0 ? " first" : ""}`}>
                  <PlantArt plant={p} size={42}><span className="rank">{i + 1}</span></PlantArt>
                  <div className="stack" style={{ gap: 6, minWidth: 0 }}>
                    <div><h3 style={{ fontSize: 17 }}>{p.name}</h3><p className="sub"><i>{p.scientific}</i> · {p.group_label}</p></div>
                    <p style={{ fontSize: 13, lineHeight: 1.55 }}>{p.reason}</p>
                    <div className="row" style={{ fontSize: 12, color: "#5d6f63" }}>Skor<div style={{ flex: 1, maxWidth: 260 }}><Bar value={p.score / top} /></div>{p.score.toFixed(2)}</div>
                  </div>
                  <button className={`btn${i === 0 ? " primary" : ""}`} onClick={() => add(p)} disabled={added[p.id]}><Plus size={16} />{added[p.id] ? "Sudah ditambah" : "Tambah ke Kebunku"}</button>
                </div>
              ))}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
