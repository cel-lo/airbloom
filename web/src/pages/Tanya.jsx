import { useEffect, useRef, useState } from "react";
import { BookOpen, Brain, Clock, Leaf, Lightbulb, RotateCcw, Send, ShieldCheck, Sprout } from "lucide-react";
import { api } from "../api.js";
import { STATUS } from "../ui.jsx";

const EXAMPLES = ["Berapa hari sekali harus disiram?", "Kapan bisa dipanen?", "Kenapa daunnya menguning?", "Pupuk apa yang cocok?"];
const BRAIN_NAME = (b) => (!b || b === "none" ? "Potongan panduan (tanpa AI)" : b);
const BADGE = { dose: ["Aturan keamanan", "warn"], pollution: ["Aturan keamanan", "warn"], no_source: ["Belum ada sumber", "mute"], fallback: ["Tanpa AI", "mute"], general: ["Pengetahuan umum · tanpa sumber", "mute"] };
const GENERAL = /^dari pengetahuan umum/i;
// Jawaban yang layak diingat untuk pertanyaan lanjutan (3 terakhir dikirim, tidak disimpan di server).
const remember = (msgs) => msgs.flatMap((m, i) => (m.q && ["ok", "general"].includes(msgs[i + 1]?.answer?.status) ? [{ q: m.q, a: msgs[i + 1].answer.text }] : [])).slice(-3);

// Jawaban asisten berupa teks biasa: baris "- " jadi daftar, **tebal** jadi <b>.
function Rich({ text }) {
  const bold = (s) => s.split(/\*\*(.+?)\*\*/g).map((x, i) => (i % 2 ? <b key={i}>{x}</b> : x));
  const blocks = [];
  text.split("\n").forEach((line) => {
    const t = line.trim();
    if (!t) return;
    const item = /^([-•*]|\d+[.)])\s+/.exec(t);
    if (item) {
      const last = blocks.at(-1);
      (last?.list ? last : (blocks.push({ list: [] }), blocks.at(-1))).list.push(t.slice(item[0].length));
    } else blocks.push({ p: t });
  });
  return blocks.map((b, i) => (b.list ? <ul key={i}>{b.list.map((x, j) => <li key={j}>{bold(x)}</li>)}</ul>
    : GENERAL.test(b.p) ? <p key={i} className="gen"><Lightbulb size={14} />{bold(b.p)}</p> : <p key={i}>{bold(b.p)}</p>));
}

export default function Tanya({ garden, params }) {
  const plants = garden.plants;
  const [gid, setGid] = useState(params.id ? Number(params.id) : null);
  const [msgs, setMsgs] = useState([]);
  const [q, setQ] = useState(params.q || "");
  const [busy, setBusy] = useState(false);
  const [brains, setBrains] = useState([]);
  const end = useRef(null);
  const gp = plants.find((p) => p.id === gid);
  useEffect(() => { api.meta().then((m) => setBrains(m.brains)).catch(() => {}); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [msgs, busy]);
  const lastBrain = [...msgs].reverse().find((m) => m.answer && m.answer.status !== "live")?.answer;

  const send = async (text) => {
    const question = text.trim();
    if (!question || busy) return;
    setQ(""); setBusy(true);
    const history = remember(msgs);
    const live = (f) => setMsgs((m) => [...m.slice(0, -1), { answer: f(m.at(-1).answer) }]);
    setMsgs((m) => [...m, { q: question }, { answer: { status: "live", text: "", chunks: [] } }]);
    try {
      await api.askStream(question, gid, history, (e) => {
        if (e.type === "delta") live((a) => ({ ...a, text: a.text + e.text }));
        else if (e.type === "reset") live((a) => ({ ...a, text: "" }));
        else if (e.type === "done") live(() => e);
      });
    } catch (x) {
      live(() => ({ status: "error", text: x.message, chunks: [], brain: null }));
    }
    setBusy(false);
  };

  return (
    <div className="page" style={{ overflow: "hidden" }}>
      <div className="chat">
        <div className="stack" style={{ minHeight: 0, overflow: "auto", paddingRight: 2 }}>
          <div className="glass panel list" style={{ padding: 12 }}>
            <p className="cap" style={{ margin: "4px 8px 8px" }}>Tanya tentang</p>
            <button className={gid === null ? "on" : ""} onClick={() => setGid(null)}><Leaf size={16} color="#1e9e55" style={{ marginTop: 2 }} /><div><b>Umum</b><small>Tanpa tanaman tertentu</small></div></button>
            {plants.map((p) => (
              <button key={p.id} className={gid === p.id ? "on" : ""} onClick={() => setGid(p.id)}>
                <i className="dotc" style={{ background: STATUS[p.status]?.color }} />
                <div><b>{p.nickname}</b><small>{p.plant?.name} · {STATUS[p.status]?.text}</small></div>
              </button>
            ))}
          </div>
          {gp && (
            <div className="glass panel stack" style={{ padding: 16, gap: 8 }}>
              <p className="cap">Konteks yang dibaca</p>
              <p style={{ fontSize: 13, lineHeight: 1.55 }}>Panduan <b>{gp.plant?.name}</b>, umur {gp.age_days} hari, dan {Math.min(gp.entries.length, 5)} catatan terakhir dari Kebunku.</p>
            </div>
          )}
          <div className="glass panel stack" style={{ padding: 16, gap: 8 }}>
            <p className="cap">Otak yang menjawab</p>
            <div className="row"><div className="logo" style={{ width: 34, height: 34, borderRadius: 10, boxShadow: "none" }}><Brain size={17} /></div>
              <div><b style={{ fontSize: 13.5 }}>{lastBrain ? BRAIN_NAME(lastBrain.brain) : BRAIN_NAME(brains[0])}</b>
                <p className="sub">{brains.length ? `Cadangan: ${brains.slice(1).join(", ") || "potongan panduan"}` : "Menjawab dari potongan panduan saja"}</p></div></div>
          </div>
          <div className="note plain" style={{ fontSize: 12.5 }}><ShieldCheck size={16} color="#1e9e55" />Jawaban mengutamakan panduan bersumber; bagian tanpa sumber selalu ditandai. Asisten tidak memberi dosis obat atau pupuk kimia.</div>
        </div>

        <div className="glass convo">
          <div className="top">
            <div className="logo"><Sprout size={20} /></div>
            <div style={{ flex: 1 }}><h2 style={{ fontSize: 17 }}>Tanya Master</h2><p className="sub">{gp ? `Tentang ${gp.nickname} (${gp.plant?.name})` : "Pertanyaan umum seputar merawat tanaman"}</p></div>
            {msgs.length > 0 && <button className="btn ghost" style={{ padding: "8px 12px", fontSize: 13 }} onClick={() => setMsgs([])} disabled={busy}><RotateCcw size={14} />Percakapan baru</button>}
          </div>
          <div className="msgs">
            {msgs.length === 0 && (
              <div className="stack" style={{ margin: "auto", alignItems: "center", textAlign: "center", color: "#5d6f63", maxWidth: 420 }}>
                <BookOpen size={38} color="#1e9e55" /><h2 style={{ color: "#14301f" }}>Mau tanya apa hari ini?</h2>
                <p>Jawaban mengutamakan panduan tanaman yang bersumber, lengkap dengan tautannya. Boleh tanya lanjutan, Master ingat obrolan ini.</p>
              </div>
            )}
            {msgs.map((m, i) => m.q ? <div key={i} className="msg-user fade">{m.q}</div> : m.answer.status === "live" && !m.answer.text ? (
              <div key={i} className="msg-bot"><div className="av"><Sprout size={17} /></div><div className="bubble typing"><span /><span /><span /></div></div>
            ) : (
              <div key={i} className="msg-bot fade">
                <div className="av"><Sprout size={17} /></div>
                <div className="bubble">
                  {BADGE[m.answer.status] && <span className={`pill ${BADGE[m.answer.status][1]}`} style={{ marginBottom: 8 }}><ShieldCheck size={12} />{BADGE[m.answer.status][0]}</span>}
                  {m.answer.status === "error" ? <p className="err">{m.answer.text}</p> : <Rich text={m.answer.text} />}
                  {m.answer.chunks.length > 0 && (
                    <div className="srcs">
                      {[...new Map(m.answer.chunks.flatMap((c) => c.sources).map((s) => [s.url, s])).values()].slice(0, 4)
                        .map((s) => <a key={s.url} href={s.url} target="_blank" rel="noreferrer"><BookOpen size={12} />{s.title}</a>)}
                    </div>
                  )}
                  {m.answer.brain !== undefined && !["error", "live"].includes(m.answer.status) && (
                    <p className="sub row" style={{ gap: 6, marginTop: 8 }}><Brain size={12} />{BRAIN_NAME(m.answer.brain)}<Clock size={12} style={{ marginLeft: 6 }} />{m.answer.seconds} detik · {m.answer.chunks.length} potongan panduan</p>
                  )}
                </div>
              </div>
            ))}
            <div ref={end} />
          </div>
          <div className="composer">
            <div className="sugg">{EXAMPLES.map((e) => <button key={e} onClick={() => send(gp ? `${e.replace(/\?$/, "")} untuk ${gp.plant?.name.toLowerCase()}?` : e)} disabled={busy}>{e}</button>)}</div>
            <form onSubmit={(e) => { e.preventDefault(); send(q); }}>
              <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={1000} placeholder={gp ? `Tanya tentang ${gp.nickname}…` : "Tulis pertanyaanmu…"} />
              <button className="btn primary" disabled={busy || !q.trim()} aria-label="Kirim"><Send size={17} /></button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
