import { useEffect, useRef, useState } from "react";
import { Ban, Camera, Info, Lightbulb, Loader2, MessageCircle, Save, ShieldCheck, Upload, TriangleAlert } from "lucide-react";
import { api } from "../api.js";
import { Bar, fmtDate, go, pct, STATUS, StatusPill } from "../ui.jsx";
import Select from "../Select.jsx";

export default function CekFoto({ garden, params, reload, notify }) {
  const plants = garden.plants;
  const [gid, setGid] = useState(Number(params.id) || plants.find((p) => p.plant?.photo_check)?.id || plants[0]?.id);
  const [file, setFile] = useState(null);
  const [url, setUrl] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [saved, setSaved] = useState(false);
  const input = useRef(null);
  const gp = plants.find((p) => p.id === gid);
  const supported = gp?.plant?.photo_check;
  useEffect(() => () => url && URL.revokeObjectURL(url), [url]);

  const pick = (f) => {
    if (!f) return;
    setFile(f); setUrl(URL.createObjectURL(f)); setRes(null); setErr(""); setSaved(false);
  };
  const check = async () => {
    setBusy(true); setErr(""); setRes(null); setSaved(false);
    const f = new FormData(); f.append("garden_plant_id", gid); f.append("photo", file);
    try { setRes(await api.diagnose(f)); } catch (x) { setErr(x.message); }
    setBusy(false);
  };
  const best = res?.top?.[0];
  const label = res?.status === "ok" ? `Cek foto: kemungkinan ${best.name} (${pct(best.prob)})` : "Cek foto: belum yakin";
  const save = async () => {
    const f = new FormData(); f.append("garden_plant_id", gid); f.append("note", label); f.append("photo", file);
    try { await api.saveDiagnosis(f); setSaved(true); await reload(); notify("Hasil cek tersimpan di riwayat Kebunku."); } catch (x) { notify(x.message); }
  };
  const ask = () => go("/tanya", { id: gid, q: res?.status === "ok" ? `Daun ${gp.nickname} kemungkinan ${best.name}. Apa yang sebaiknya aku lakukan?` : `Daun ${gp.nickname} terlihat bermasalah. Apa yang perlu aku periksa?` });
  const history = (gp?.entries || []).filter((e) => e.kind === "cek_foto");
  const step = res ? 3 : file ? 2 : 1;

  return (
    <div className="page">
      <div className="head glass">
        <div><h1>Cek Foto Daun</h1><p>Perkiraan penyakit daun dari foto. Bukan diagnosis pasti.</p></div>
        <div className="grow" />
        <div className="steps">
          {["Pilih tanaman", "Unggah foto", "Hasil"].map((s, i) => (
            <span key={s} className="row" style={{ gap: 10 }}>
              {i > 0 && <i className="ln" />}
              <span className={`s ${i + 1 < step ? "done" : i + 1 === step ? "now" : ""}`}><span className="d">{i + 1}</span>{s}</span>
            </span>
          ))}
        </div>
      </div>

      {plants.length === 0 ? <div className="glass panel"><p className="muted">Tambahkan tanaman ke Kebunku dulu, lalu cek daunnya di sini.</p></div> : (
        <div className="saran" style={{ gridTemplateColumns: "420px minmax(0,1fr)" }}>
          <div className="glass panel stack">
            <div className="field"><span>Tanaman dari Kebunku</span>
              <Select label="Tanaman dari Kebunku" value={gid} onChange={(v) => { setGid(v); setRes(null); setSaved(false); }}
                options={plants.map((p) => ({ value: p.id, label: p.nickname, icon: p.plant?.photo_check ? Camera : Ban,
                  color: p.plant?.photo_check ? STATUS[p.status]?.color : "#9fb4a6",
                  hint: `${p.plant?.name} · ${p.plant?.photo_check ? STATUS[p.status]?.text : "belum bisa dicek foto"}` }))} />
            </div>
            {!supported && <div className="note warn"><TriangleAlert size={16} />Cek foto baru mendukung cabai, tomat, kentang, jagung, dan stroberi. {gp?.plant?.name} belum bisa dicek.</div>}
            <div className="photo" onClick={() => !url && input.current.click()} style={{ cursor: url ? "default" : "pointer" }}
              onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files[0]); }}>
              {url ? <><img src={url} alt="Foto daun yang dicek" /><i className="corner c1" /><i className="corner c2" /><i className="corner c3" /><i className="corner c4" /></> : (
                <div className="empty"><Upload size={34} color="#1e9e55" /><b style={{ color: "#14301f" }}>Seret foto ke sini atau klik</b><small>JPG atau PNG, maks 10 MB</small></div>
              )}
            </div>
            <input ref={input} type="file" accept="image/*" hidden onChange={(e) => { pick(e.target.files[0]); e.target.value = ""; }} />
            <div className="grid2">
              <button className="btn" onClick={() => input.current.click()}><Camera size={16} />{file ? "Ganti foto" : "Pilih foto"}</button>
              <button className="btn primary" disabled={!file || !supported || busy} onClick={check}>{busy ? <><Loader2 size={16} className="spin" />Memeriksa…</> : "Cek sekarang"}</button>
            </div>
            <div className="note plain"><Lightbulb size={16} color="#e8890d" />Foto satu daun yang bergejala dari dekat, dengan cahaya terang dan latar polos.</div>
          </div>

          <div className="glass panel stack">
            {err && <div className="note warn"><TriangleAlert size={16} />{err}</div>}
            {!res && !err && (
              <div className="stack" style={{ alignItems: "center", textAlign: "center", padding: "60px 20px", color: "#5d6f63" }}>
                <Camera size={40} color="#1e9e55" /><h2 style={{ color: "#14301f" }}>Hasil perkiraan muncul di sini</h2>
                <p>Pilih tanaman, unggah foto daunnya, lalu tekan <b>Cek sekarang</b>.</p>
              </div>
            )}
            {res?.status === "unsupported" && <div className="note warn"><TriangleAlert size={16} />{res.message}</div>}
            {res && res.status !== "unsupported" && (
              <div className="stack fade">
                <div className="between" style={{ alignItems: "flex-start" }}>
                  <div><p className="cap">Hasil perkiraan · {gp.nickname}</p>
                    <p className="result-name" style={{ color: res.status === "ok" ? (best.healthy ? "#1e9e55" : "#c2650a") : "#14301f" }}>{res.status === "ok" ? best.name : "Belum yakin"}</p></div>
                  {res.status === "ok" && <span className={`pill ${best.healthy ? "ok" : "warn"}`} style={{ height: 30, fontSize: 13 }}>Keyakinan {pct(best.prob)}</span>}
                </div>
                {res.message && <div className="note info"><Info size={16} />{res.message}</div>}
                <div className="stack" style={{ gap: 10 }}>
                  {res.top.map((t, i) => (
                    <div key={t.name}><div className="between" style={{ fontSize: 13, marginBottom: 5 }}><span style={{ fontWeight: i ? 500 : 700 }}>{t.name}</span><b>{pct(t.prob)}</b></div><Bar value={t.prob} warn={!t.healthy} /></div>
                  ))}
                </div>
                {res.summary && <div className="note ok"><Info size={16} />{res.summary}</div>}
                {res.actions.length > 0 && (
                  <div className="stack" style={{ gap: 10 }}>
                    <h3>Yang bisa dilakukan</h3>
                    {res.actions.map((a, i) => <div key={i} className="row" style={{ alignItems: "flex-start" }}><span className="num">{i + 1}</span><p style={{ lineHeight: 1.55 }}>{a}</p></div>)}
                  </div>
                )}
                {res.sources.length > 0 && <div className="srcs">{res.sources.map((s) => <a key={s.url} href={s.url} target="_blank" rel="noreferrer">{s.title}</a>)}</div>}
                <div className="grid2">
                  <button className="btn primary" onClick={save} disabled={saved}><Save size={16} />{saved ? "Tersimpan" : "Simpan ke riwayat"}</button>
                  <button className="btn" onClick={ask}><MessageCircle size={16} />Tanya Master tentang ini</button>
                </div>
              </div>
            )}
            {history.length > 0 && (
              <div>
                <h3 style={{ marginBottom: 8 }}>Riwayat cek {gp.nickname}</h3>
                <div className="row" style={{ overflowX: "auto", gap: 10, paddingBottom: 4 }}>
                  {history.slice(0, 8).map((e) => (
                    <div key={e.id} className="tile" style={{ width: 150, padding: 6, flex: "none" }}>
                      {e.photo && <img src={e.photo} alt="" style={{ width: "100%", height: 90, objectFit: "cover", borderRadius: 12, display: "block" }} />}
                      <small style={{ display: "block", fontSize: 11.5, marginTop: 4 }}>{e.note.replace(/^Cek foto:\s*/, "")}</small>
                      <small className="sub">{fmtDate(e.on)}</small>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <p className="sub row" style={{ gap: 6 }}><ShieldCheck size={14} />Tidak ada dosis obat. Untuk obat, tanyakan ke penyuluh pertanian. <span style={{ marginLeft: "auto" }}><StatusPill status={gp?.status} /></span></p>
          </div>
        </div>
      )}
    </div>
  );
}
