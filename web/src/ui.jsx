// Potongan tampilan kecil yang dipakai banyak halaman: grafik SVG, gambar tanaman, status, tanggal.
import { Apple, Carrot, Cloud, CloudSun, Flower2, Leaf, Salad, Sofa, Sprout, Sun, Trees } from "lucide-react";

// Pilihan tempat & cahaya untuk Select.jsx (label dari API, ikon & keterangan dari sini)
const LOC = { pot_balkon: [Flower2, "#1e9e55", "Pot di balkon atau teras"], pekarangan: [Trees, "#3f7a34", "Halaman atau tanah langsung"],
  dalam_ruang: [Sofa, "#8a5a2b", "Di dalam rumah, dekat jendela"] };
const LIGHT = { rendah: [Cloud, "#5b7fa6", "Teduh, jarang kena matahari"], sedang: [CloudSun, "#3a8fd6", "Terang, tidak kena matahari langsung"],
  tinggi: [Sun, "#e8890d", "Kena matahari langsung beberapa jam"] };
const opts = (labels, look) => Object.entries(labels).map(([value, label]) => ({ value, label, icon: look[value]?.[0], color: look[value]?.[1], hint: look[value]?.[2] }));
export const locationOptions = (labels) => opts(labels, LOC);
export const lightOptions = (labels) => opts(labels, LIGHT);

export const go = (path, params) => { location.hash = path + (params ? "?" + new URLSearchParams(params) : ""); };

export const STATUS = {
  sehat: { text: "Sehat", cls: "ok", color: "#1e9e55" },
  haus: { text: "Perlu disiram", cls: "blue", color: "#3a8fd6" },
  perlu_dicek: { text: "Perlu dicek", cls: "warn", color: "#e8890d" },
  siap_panen: { text: "Siap panen", cls: "ok", color: "#8cba2e" },
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
const DAYS = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"];
export const parseDate = (s) => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
export const fmtDate = (s, year = false) => { const d = typeof s === "string" ? parseDate(s) : s; return `${d.getDate()} ${MONTHS[d.getMonth()]}${year ? ` ${d.getFullYear()}` : ""}`; };
export const fmtLong = (d) => `${DAYS[d.getDay()]}, ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
export const isoToday = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
export const daysBetween = (a, b) => Math.round((parseDate(b) - parseDate(a)) / 86400000);
export const ago = (iso, today) => {
  const n = daysBetween(iso, today);
  return n <= 0 ? "Hari ini" : n === 1 ? "Kemarin" : n < 7 ? `${n} hari lalu` : fmtDate(iso);
};
export const pct = (x) => `${Math.round(x * 100)}%`;

// Kelompok katalog → kelompok ringkas seperti di desain (Sayur / Bumbu / Hias / Buah)
export const FAMILY = { sayur_daun: "Sayur", sayur_buah: "Sayur", umbi: "Sayur", herba: "Bumbu", buah: "Buah", hias: "Hias" };
const ICON = { sayur_daun: Salad, sayur_buah: Carrot, umbi: Carrot, herba: Leaf, buah: Apple, hias: Flower2 };
const TINT = { sayur_daun: ["#e3f6d4", "#bfe3a8"], sayur_buah: ["#fde8d7", "#f6c9a6"], umbi: ["#f3e7d3", "#e2c9a0"],
  herba: ["#e0f3e3", "#b4dcbd"], buah: ["#fde3e3", "#f5b9b9"], hias: ["#f3e6f7", "#dcc3ea"] };

export function PlantArt({ plant, cover, size = 56, className = "", style, children }) {
  const group = plant?.group || "herba";
  const Icon = ICON[group] || Sprout;
  const [a, b] = TINT[group] || TINT.herba;
  return (
    <div className={`art ${className}`} style={{ background: `radial-gradient(120% 90% at 30% 20%, ${a}, ${b})`, ...style }}>
      {cover ? <img src={cover} alt="" /> : <Icon size={size} strokeWidth={1.4} color="#2f6b3f" style={{ opacity: .75 }} />}
      {children}
    </div>
  );
}

export function StatusPill({ status }) {
  const s = STATUS[status] || STATUS.sehat;
  return <span className={`pill ${s.cls}`}><i className="dotc" style={{ background: s.color }} />{s.text}</span>;
}

export const Bar = ({ value, warn }) => <div className={`bar${warn ? " warn" : ""}`}><i style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} /></div>;

export function Sparkline({ values, color = "#1e9e55", height = 34 }) {
  const w = 140, max = Math.max(1, ...values), n = Math.max(1, values.length - 1);
  const pts = values.map((v, i) => [(i / n) * w, height - 3 - (v / max) * (height - 8)]);
  const line = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(" ");
  const id = `sp${color.slice(1)}`;
  return (
    <svg viewBox={`0 0 ${w} ${height}`} width="100%" height={height} preserveAspectRatio="none" style={{ display: "block" }}>
      <defs><linearGradient id={id} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={color} stopOpacity=".28" /><stop offset="1" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      <path d={`${line} L${w},${height} L0,${height} Z`} fill={`url(#${id})`} />
      <path d={line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
      {pts.length > 0 && <circle cx={pts.at(-1)[0]} cy={pts.at(-1)[1]} r="3" fill="#fff" stroke={color} strokeWidth="2" />}
    </svg>
  );
}

export function Gauge({ value, label }) {
  const r = 46, c = Math.PI * r, v = Math.max(0, Math.min(1, value));
  return (
    <svg viewBox="0 0 120 70" width="100%" height="76">
      <path d="M14 62 A46 46 0 0 1 106 62" fill="none" stroke="rgba(20,48,31,.08)" strokeWidth="12" strokeLinecap="round" />
      <path d="M14 62 A46 46 0 0 1 106 62" fill="none" stroke="#1e9e55" strokeWidth="12" strokeLinecap="round"
        strokeDasharray={`${c * v} ${c}`} style={{ transition: "stroke-dasharray .8s" }} />
      <text x="60" y="60" textAnchor="middle" fontSize="22" fontWeight="800" fill="#14301f">{label}</text>
    </svg>
  );
}

export function Donut({ parts, total, label }) {
  const r = 52, c = 2 * Math.PI * r;
  let off = 0;
  return (
    <svg viewBox="0 0 140 140" width="140" height="140">
      <circle cx="70" cy="70" r={r} fill="none" stroke="rgba(20,48,31,.07)" strokeWidth="18" />
      {parts.map((p) => {
        const len = total ? (p.value / total) * c : 0;
        const el = <circle key={p.name} cx="70" cy="70" r={r} fill="none" stroke={p.color} strokeWidth="18"
          strokeDasharray={`${Math.max(0, len - 3)} ${c}`} strokeDashoffset={-off} transform="rotate(-90 70 70)" />;
        off += len;
        return el;
      })}
      <text x="70" y="70" textAnchor="middle" fontSize="30" fontWeight="800" fill="#14301f">{total}</text>
      <text x="70" y="90" textAnchor="middle" fontSize="11" fill="#5d6f63">{label}</text>
    </svg>
  );
}
