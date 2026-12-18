// Kebun 3D low-poly untuk halaman Kebunku. Data datang dari Streamlit (args.tiles), klik dikirim balik.
import * as THREE from "three";
import { OrbitControls } from "./three/OrbitControls.js";

const HEIGHT = 520;
const TILE = 2.4;
const STATUS = {
  sehat: { color: "#2fa865", text: "Sehat", icon: "" },
  haus: { color: "#3a8fd6", text: "Perlu disiram", icon: "💧" },
  perlu_dicek: { color: "#e8890d", text: "Perlu dicek", icon: "!" },
  siap_panen: { color: "#8cba2e", text: "Siap panen", icon: "✨" },
};

// ---------- Streamlit component protocol (tanpa pustaka tambahan) ----------
const send = (type, extra) => window.parent.postMessage({ isStreamlitMessage: true, type, ...extra }, "*");
window.addEventListener("message", (ev) => {
  if (ev.data && ev.data.type === "streamlit:render") render(ev.data.args || {});
});
send("streamlit:componentReady", { apiVersion: 1 });
send("streamlit:setFrameHeight", { height: HEIGHT });

// ---------- Dunia ----------
const stage = document.getElementById("stage");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
stage.prepend(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200);
camera.position.set(14, 13, 14);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.enablePan = false;
controls.minPolarAngle = 0.55;
controls.maxPolarAngle = 1.15;
controls.minZoom = 0.6;
controls.maxZoom = 2.4;

scene.add(new THREE.HemisphereLight(0xfff8ea, 0xa8c98a, 1.6));
const sun = new THREE.DirectionalLight(0xfff0d8, 2.4);
sun.position.set(8, 16, 6);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.radius = 4;
sun.shadow.bias = -0.0008;
Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 50 });
scene.add(sun);

const mats = new Map();
function mat(hex) {
  if (!mats.has(hex)) mats.set(hex, new THREE.MeshStandardMaterial({ color: hex, roughness: 0.92, flatShading: true }));
  return mats.get(hex);
}
function mesh(geo, hex, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geo, mat(hex));
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = true;
  return m;
}
function rng(seed) { // mulberry32: dekorasi acak tapi sama setiap kali dibuka
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const shade = (hex, toward, k) => "#" + new THREE.Color(hex).lerp(new THREE.Color(toward), k).getHexString();

// ---------- Bentuk dasar tanaman ----------
const G = {
  leaf: new THREE.SphereGeometry(1, 6, 4),
  ball: new THREE.IcosahedronGeometry(1, 0),
  blade: new THREE.ConeGeometry(1, 1, 4),
  stem: new THREE.CylinderGeometry(1, 1, 1, 5),
  fruit: new THREE.SphereGeometry(1, 7, 5),
  chili: new THREE.ConeGeometry(1, 1, 6),
};
function leaf(g, hex, len, angle, tilt, y = 0.05, w = 0.45) {
  const m = mesh(G.leaf, hex);
  m.scale.set(len * w, len * 0.14, len);
  const pivot = new THREE.Group();
  pivot.rotation.y = angle;
  m.position.set(0, y, len * 0.75);
  m.rotation.x = -tilt;
  pivot.add(m);
  g.add(pivot);
  return m;
}
function rosette(g, c, r, n = 9, len = 0.55, tilt = 0.5) {
  for (let i = 0; i < n; i++) leaf(g, c.leaf(i), len * (0.75 + r() * 0.4), (i / n) * Math.PI * 2 + r(), tilt + r() * 0.3, 0.05 + (i % 3) * 0.06);
  for (let i = 0; i < 4; i++) leaf(g, c.leaf(i + n), len * 0.55, (i / 4) * Math.PI * 2, 1.0, 0.2);
}
function bush(g, c, r, size = 0.5, h = 0.9) {
  const stem = mesh(G.stem, "#7a5a3a", 0, h * 0.3, 0); stem.scale.set(0.05, h * 0.6, 0.05); g.add(stem);
  for (let i = 0; i < 10; i++) {
    const a = (i / 10) * Math.PI * 2 + r(), d = i < 3 ? r() * 0.15 : size * (0.45 + r() * 0.4);
    const b = mesh(G.ball, c.leaf(i), Math.cos(a) * d, h * (i < 3 ? 0.9 + r() * 0.2 : 0.45 + r() * 0.4), Math.sin(a) * d);
    b.scale.setScalar(size * (0.42 + r() * 0.25));
    b.rotation.set(r() * 3, r() * 3, r() * 3);
    g.add(b);
  }
}
function blades(g, c, r, n = 12, h = 1.3, w = 0.06) {
  for (let i = 0; i < n; i++) {
    const b = mesh(G.blade, c.leaf(i), (r() - 0.5) * 0.3, 0, (r() - 0.5) * 0.3);
    const hh = h * (0.7 + r() * 0.4);
    b.scale.set(w, hh, w * 0.5);
    b.position.y = hh / 2;
    b.rotation.set((r() - 0.5) * 0.5, r() * 3, (r() - 0.5) * 0.5);
    g.add(b);
  }
}
function fruits(g, r, hex, n, h, spread, shape = "round", size = 0.11) {
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + r() * 0.6, d = spread * (0.95 + r() * 0.25);
    const f = mesh(shape === "chili" ? G.chili : G.fruit, hex, Math.cos(a) * d, h * (0.4 + r() * 0.45), Math.sin(a) * d);
    if (shape === "chili") { f.scale.set(size * 0.5, size * 3, size * 0.5); f.rotation.x = Math.PI + (r() - 0.5) * 0.6; }
    else if (shape === "long") { f.scale.set(size * 0.6, size * 3.2, size * 0.6); f.rotation.z = (r() - 0.5) * 0.8; }
    else f.scale.setScalar(size * (0.8 + r() * 0.4));
    g.add(f);
  }
}
function flowers(g, r, hex, n, h, spread) {
  for (let i = 0; i < n; i++) {
    const a = r() * Math.PI * 2, d = spread * r();
    const f = mesh(G.ball, hex, Math.cos(a) * d, h * (0.6 + r() * 0.5), Math.sin(a) * d);
    f.scale.setScalar(0.09 + r() * 0.05);
    g.add(f);
    const eye = mesh(G.fruit, "#ffe27a", f.position.x, f.position.y + 0.05, f.position.z);
    eye.scale.setScalar(0.04);
    g.add(eye);
  }
}

// Resep per tanaman. Yang tidak ada di sini memakai resep kelompoknya.
const R = {
  cabai: { form: "bush", leaf: "#4f9a3f", fruit: "#e2392d", shape: "chili", n: 9 },
  tomat: { form: "bush", leaf: "#5aa046", fruit: "#e8452f", shape: "round", n: 7, fs: 0.15, h: 1.15, size: 0.6 },
  terong: { form: "bush", leaf: "#5c8f45", fruit: "#6b3a8c", shape: "long", n: 4, fs: 0.12 },
  mentimun: { form: "bush", leaf: "#5fa548", fruit: "#3f7a34", shape: "long", n: 4, fs: 0.1 },
  "kacang-panjang": { form: "trellis", leaf: "#64a84a", fruit: "#7fbf4a" },
  jagung: { form: "corn", leaf: "#78b04c" },
  stroberi: { form: "rosette", leaf: "#4f9a3f", fruit: "#e8364a", n: 5, len: 0.4 },
  kentang: { form: "bush", leaf: "#6aa64e", flower: "#f4f0ff" },
  bayam: { form: "rosette", leaf: "#3f8f3a", len: 0.55 },
  kangkung: { form: "rosette", leaf: "#5bac45", len: 0.6, tilt: 0.3 },
  "sawi-hijau": { form: "rosette", leaf: "#6cb84e", len: 0.6 },
  selada: { form: "rosette", leaf: "#9fd56a", len: 0.5, tilt: 0.8 },
  pakcoy: { form: "rosette", leaf: "#7cc35a", len: 0.55, tilt: 0.25 },
  kemangi: { form: "bush", leaf: "#4c9a45", size: 0.42, h: 0.7, flower: "#e9e1f5" },
  mint: { form: "bush", leaf: "#68b85a", size: 0.38, h: 0.55 },
  serai: { form: "blades", leaf: "#8cbf5a", h: 1.5 },
  "daun-bawang": { form: "blades", leaf: "#5fae4e", h: 1.0, w: 0.05 },
  jahe: { form: "blades", leaf: "#5ea04a", h: 1.1, w: 0.1 },
  kunyit: { form: "rosette", leaf: "#5aa24c", len: 0.7, tilt: 0.15 },
  seledri: { form: "rosette", leaf: "#5daa48", len: 0.5, tilt: 0.2 },
  "lidah-mertua": { form: "sword", leaf: "#3f7d3b", edge: "#c9c45a", pot: true },
  "lidah-buaya": { form: "spiky", leaf: "#7fae8a", pot: true },
  "sirih-gading": { form: "trail", leaf: "#7cbc4c", pot: true },
  monstera: { form: "bigleaf", leaf: "#2f7d3a", pot: true },
  keladi: { form: "bigleaf", leaf: "#d96a86", pot: true },
  zamioculcas: { form: "blades", leaf: "#2e6e32", h: 1.0, w: 0.09, pot: true },
  puring: { form: "bush", leaf: "#d9902e", leaf2: "#b8432f", pot: true },
  "tapak-dara": { form: "bush", leaf: "#4f9a3f", flower: "#f08bb4", pot: true, size: 0.4, h: 0.6 },
  "lili-paris": { form: "blades", leaf: "#a9d27a", h: 0.7, w: 0.07, pot: true },
  "kembang-sepatu": { form: "bush", leaf: "#3f8a3a", flower: "#e2384a", pot: true },
  bugenvil: { form: "bush", leaf: "#4f8f3a", flower: "#d6338f", pot: true },
};
const BY_GROUP = {
  sayur_daun: { form: "rosette", leaf: "#5aaa48" }, sayur_buah: { form: "bush", leaf: "#55a044", fruit: "#e2392d" },
  herba: { form: "bush", leaf: "#5aa24c", size: 0.4, h: 0.6 }, hias: { form: "bush", leaf: "#4a9a48", pot: true },
  umbi: { form: "bush", leaf: "#6aa64e" }, buah: { form: "bush", leaf: "#55a044", fruit: "#f0a020" },
  lainnya: { form: "bush", leaf: "#6aa64e" },
};

function buildPlant(tile) {
  const rec = R[tile.plant_id] || BY_GROUP[tile.group] || BY_GROUP.lainnya;
  const r = rng(tile.id * 9973 + 7);
  const sick = tile.status === "perlu_dicek", thirsty = tile.status === "haus";
  const c = { // warna daun menurut status: dicek → sebagian kuning, haus → pucat kecokelatan
    leaf: (i) => {
      let base = rec.leaf2 && i % 2 ? rec.leaf2 : rec.leaf;
      if (sick && i % 3 === 0) base = "#d4bf4f";
      if (thirsty) base = shade(base, "#b59a5e", 0.4);
      return base;
    },
  };
  const g = new THREE.Group();
  switch (rec.form) {
    case "rosette": rosette(g, c, r, rec.n || 9, rec.len || 0.55, rec.tilt ?? 0.5); break;
    case "blades": blades(g, c, r, 14, rec.h || 1.2, rec.w || 0.06); break;
    case "sword": for (let i = 0; i < 7; i++) {
        const b = mesh(G.blade, i % 2 ? rec.leaf : shade(rec.leaf, rec.edge, 0.25), (r() - 0.5) * 0.3, 0, (r() - 0.5) * 0.3);
        b.scale.set(0.13, 0.95 + r() * 0.35, 0.04); b.position.y = b.scale.y / 2; b.rotation.set((r() - 0.5) * 0.25, r() * 3, (r() - 0.5) * 0.25);
        g.add(b);
      } break;
    case "spiky": for (let i = 0; i < 10; i++) {
        const b = mesh(G.blade, c.leaf(i), 0, 0, 0);
        const p = new THREE.Group(); p.rotation.y = (i / 10) * Math.PI * 2;
        b.scale.set(0.1, 0.9, 0.05); b.position.set(0, 0.35, 0.2); b.rotation.x = 0.55; p.add(b); g.add(p);
      } break;
    case "bigleaf": for (let i = 0; i < 6; i++) {
        const stem = mesh(G.stem, "#4f7f3a", 0, 0, 0); stem.scale.set(0.03, 0.9, 0.03);
        const p = new THREE.Group(); p.rotation.y = (i / 6) * Math.PI * 2 + r();
        stem.position.set(0, 0.45, 0.15); stem.rotation.x = 0.35; p.add(stem);
        const lf = mesh(G.leaf, c.leaf(i), 0, 0.95, 0.42); lf.scale.set(0.38, 0.05, 0.42); lf.rotation.x = -0.4; p.add(lf);
        g.add(p);
      } break;
    case "trail": rosette(g, c, r, 7, 0.4, 0.2); for (let i = 0; i < 5; i++) {
        const a = (i / 5) * Math.PI * 2;
        for (let k = 0; k < 4; k++) { const lf = mesh(G.leaf, c.leaf(k), Math.cos(a) * 0.55, -0.1 - k * 0.18, Math.sin(a) * 0.55); lf.scale.set(0.12, 0.04, 0.14); g.add(lf); }
      } break;
    case "corn": {
      const stalk = mesh(G.stem, "#8cbf5a", 0, 0.9, 0); stalk.scale.set(0.06, 1.8, 0.06); g.add(stalk);
      for (let i = 0; i < 7; i++) leaf(g, c.leaf(i), 0.7, i * 2.4, 0.2, 0.3 + i * 0.2, 0.18);
      if (tile.growth >= 0.7) { const cob = mesh(G.fruit, "#f2c84b", 0.12, 1.0, 0); cob.scale.set(0.1, 0.25, 0.1); g.add(cob); }
    } break;
    case "trellis": {
      for (const x of [-0.4, 0.4]) { const p = mesh(G.stem, "#b98a5a", x, 0.8, 0); p.scale.set(0.03, 1.6, 0.03); g.add(p); }
      const bar = mesh(G.stem, "#b98a5a", 0, 1.55, 0); bar.scale.set(0.025, 0.85, 0.025); bar.rotation.z = Math.PI / 2; g.add(bar);
      for (let i = 0; i < 14; i++) { const lf = mesh(G.leaf, c.leaf(i), (r() - 0.5) * 0.8, 0.2 + r() * 1.3, (r() - 0.5) * 0.15); lf.scale.set(0.14, 0.05, 0.12); lf.rotation.set(r(), r() * 3, r()); g.add(lf); }
    } break;
    default: bush(g, c, r, rec.size || 0.5, rec.h || 0.9);
  }
  const grown = tile.growth >= 0.7 || tile.status === "siap_panen";
  const h = rec.h || 0.9;
  if (grown && rec.fruit && rec.form !== "corn") {
    if (rec.form === "rosette") fruits(g, r, rec.fruit, rec.n || 5, 0.25, 0.45, "round", 0.08);
    else if (rec.form === "trellis") fruits(g, r, rec.fruit, 6, 1.6, 0.35, "long", 0.07);
    else fruits(g, r, rec.fruit, rec.n || 6, h, (rec.size || 0.5) * 1.15, rec.shape, rec.fs || 0.11);
  }
  if (grown && rec.flower) flowers(g, r, rec.flower, 8, h, (rec.size || 0.5) * 1.1);
  if (thirsty) g.rotation.z = 0.08; // sedikit layu
  g.scale.setScalar(tile.growth * 1.45);
  return { group: g, pot: !!rec.pot };
}

// ---------- Petak, pulau, dekorasi ----------
function bed(x, z, potted) {
  const g = new THREE.Group();
  g.position.set(x, 0, z);
  if (potted) {
    const pot = mesh(new THREE.CylinderGeometry(0.55, 0.42, 0.65, 10), "#d9825b", 0, 0.33, 0);
    const rim = mesh(new THREE.CylinderGeometry(0.62, 0.62, 0.14, 10), "#e39470", 0, 0.66, 0);
    const soil = mesh(new THREE.CylinderGeometry(0.52, 0.52, 0.05, 10), "#6e4a30", 0, 0.7, 0);
    g.add(pot, rim, soil);
    const tiles = mesh(new THREE.BoxGeometry(1.7, 0.06, 1.7), "#efe3cc", 0, 0.03, 0); // alas ubin teras
    g.add(tiles);
    g.userData.top = 0.72;
  } else {
    const W = 1.9, H = 0.42, T = 0.14;
    const wood = "#c8915a", wood2 = "#b67f4c";
    g.add(mesh(new THREE.BoxGeometry(W, H, T), wood, 0, H / 2, -W / 2 + T / 2));
    g.add(mesh(new THREE.BoxGeometry(W, H, T), wood2, 0, H / 2, W / 2 - T / 2));
    g.add(mesh(new THREE.BoxGeometry(T, H, W - 2 * T), wood2, -W / 2 + T / 2, H / 2, 0));
    g.add(mesh(new THREE.BoxGeometry(T, H, W - 2 * T), wood, W / 2 - T / 2, H / 2, 0));
    g.add(mesh(new THREE.BoxGeometry(W - 2 * T, H - 0.06, W - 2 * T), "#7a5134", 0, (H - 0.06) / 2, 0));
    g.userData.top = H - 0.06;
  }
  return g;
}

function island(cols, rows, r) {
  const g = new THREE.Group();
  const w = cols * TILE + 1.6, d = rows * TILE + 1.6;
  const top = mesh(new THREE.BoxGeometry(w, 0.4, d), "#a5d46e", 0, -0.2, 0);
  const lip = mesh(new THREE.BoxGeometry(w + 0.08, 0.16, d + 0.08), "#93c65e", 0, -0.42, 0);
  const dirt = mesh(new THREE.BoxGeometry(w - 0.1, 0.9, d - 0.1), "#b98b5e", 0, -0.95, 0);
  const dirt2 = mesh(new THREE.BoxGeometry(w - 0.5, 0.35, d - 0.5), "#a57a50", 0, -1.55, 0);
  g.add(top, lip, dirt, dirt2);
  const post = new THREE.BoxGeometry(0.12, 0.55, 0.12), rail = new THREE.BoxGeometry(1, 0.07, 0.06);
  for (const [len, axis] of [[w, "x"], [d, "z"]]) { // pagar kayu di dua sisi belakang
    const n = Math.round(len / 1.1);
    for (let i = 0; i <= n; i++) {
      const s = -len / 2 + 0.25 + (i * (len - 0.5)) / n;
      g.add(mesh(post, "#c79a66", axis === "x" ? s : -w / 2 + 0.2, 0.27, axis === "x" ? -d / 2 + 0.2 : s));
    }
    for (const y of [0.2, 0.42]) {
      const b = mesh(rail, "#d6ab78", axis === "x" ? 0 : -w / 2 + 0.2, y, axis === "x" ? -d / 2 + 0.2 : 0);
      b.scale.x = len - 0.5;
      if (axis === "z") b.rotation.y = Math.PI / 2;
      g.add(b);
    }
  }
  for (const [sx, sz] of [[1, -1], [-1, 1]]) { // semak bulat di sudut
    for (let i = 0; i < 3; i++) {
      const b = mesh(G.ball, ["#7dbb55", "#8cc95f", "#6aac4a"][i], sx * (w / 2 - 0.45) + (r() - 0.5) * 0.4, 0.25 + i * 0.12, sz * (d / 2 - 0.45) + (r() - 0.5) * 0.4);
      b.scale.setScalar(0.32 - i * 0.05);
      g.add(b);
    }
  }
  for (let i = 0; i < 18; i++) { // batu di sisi tanah
    const side = i % 4, t = r() - 0.5;
    const s = mesh(G.ball, r() > 0.5 ? "#cdbfa8" : "#9c7a55", 0, -0.8 - r() * 1.0, 0);
    s.scale.setScalar(0.12 + r() * 0.16);
    if (side < 2) s.position.set(t * (w - 0.6), s.position.y, (side ? 1 : -1) * (d / 2 - 0.05));
    else s.position.set((side === 2 ? 1 : -1) * (w / 2 - 0.05), s.position.y, t * (d - 0.6));
    g.add(s);
  }
  const free = (x, z) => Math.abs(((x + w / 2 - 0.8) % TILE) - TILE / 2) > TILE * 0.42 || Math.abs(((z + d / 2 - 0.8) % TILE) - TILE / 2) > TILE * 0.42;
  for (let i = 0; i < 70; i++) { // rumput, bunga liar, batu kecil
    const x = (r() - 0.5) * (w - 0.4), z = (r() - 0.5) * (d - 0.4);
    if (!free(x, z)) continue;
    const k = r();
    if (k < 0.55) {
      for (let j = 0; j < 3; j++) { const b = mesh(G.blade, j % 2 ? "#7fbf4f" : "#94cc5c", x + (r() - 0.5) * 0.12, 0.1, z + (r() - 0.5) * 0.12); b.scale.set(0.04, 0.22, 0.02); b.rotation.set((r() - 0.5) * 0.6, r() * 3, (r() - 0.5) * 0.6); g.add(b); }
    } else if (k < 0.8) {
      const f = mesh(G.ball, ["#ffffff", "#ffd5e5", "#fff0a8"][Math.floor(r() * 3)], x, 0.08, z); f.scale.setScalar(0.06); g.add(f);
    } else {
      const s = mesh(G.ball, "#ddd3c1", x, 0.04, z); s.scale.set(0.16 + r() * 0.1, 0.07, 0.13 + r() * 0.08); s.rotation.y = r() * 3; g.add(s);
    }
  }
  for (let i = 0; i < cols * 2; i++) { // batu pijakan di depan
    const s = mesh(new THREE.CylinderGeometry(0.22, 0.24, 0.06, 7), "#e9e0cf", -w / 2 + 0.7 + i * (w - 1.4) / (cols * 2 - 1), 0.02, d / 2 - 0.45);
    s.rotation.y = r() * 3; g.add(s);
  }
  return { group: g, w, d };
}

// ---------- Render dari data ----------
let world = null, last = "", selectedId = null, labels = [], sparkles = [];
const pickables = [];

function render(args) {
  const tiles = args.tiles || [];
  selectedId = args.selected ?? null;
  const key = JSON.stringify(tiles);
  if (key === last) return updateSelection();
  last = key;
  if (world) scene.remove(world);
  labels.forEach((l) => l.el.remove());
  labels = []; sparkles = []; pickables.length = 0;

  world = new THREE.Group();
  const cols = Math.max(2, Math.ceil(Math.sqrt(tiles.length))), rows = Math.max(2, Math.ceil(tiles.length / cols));
  const land = island(cols, rows, rng(42));
  world.add(land.group);
  tiles.forEach((t, i) => {
    const x = (i % cols - (cols - 1) / 2) * TILE, z = (Math.floor(i / cols) - (rows - 1) / 2) * TILE;
    const { group: plant, pot } = buildPlant(t);
    const b = bed(x, z, pot);
    plant.position.y = b.userData.top;
    plant.userData.phase = i * 1.7;
    b.add(plant);
    b.userData.tile = t;
    b.userData.plant = plant;
    world.add(b);
    pickables.push(b);
    if (t.status === "siap_panen") for (let k = 0; k < 4; k++) {
      const s = mesh(new THREE.OctahedronGeometry(0.07, 0), "#fff3a6", 0, 0, 0);
      s.material = new THREE.MeshBasicMaterial({ color: "#fff6b8" });
      s.userData = { base: new THREE.Vector3(x, 1.4, z), phase: k * 1.6 };
      world.add(s); sparkles.push(s);
    }
    const el = document.createElement("div");
    el.className = "label";
    const st = STATUS[t.status] || STATUS.sehat;
    el.innerHTML = (st.icon ? `<span class="badge" style="border-color:${st.color};color:${st.color}">${st.icon}</span>` : "")
      + `<span class="name"><span class="dot" style="background:${st.color}"></span><span></span><span class="st">${st.text}</span></span>`;
    el.querySelector(".name").children[1].textContent = t.nickname; // nama dari pengguna: jangan dirakit sebagai HTML
    el.classList.toggle("quiet", !st.icon);
    el.addEventListener("click", () => pick(t.id));
    stage.appendChild(el);
    labels.push({ el, bed: b, anchor: new THREE.Vector3(x, new THREE.Box3().setFromObject(b).max.y + 0.25, z) });
  });
  scene.add(world);
  updateSelection();
  fit();
}

let ring = null;
function updateSelection() {
  if (ring) { ring.parent && ring.parent.remove(ring); ring = null; }
  for (const l of labels) l.el.classList.toggle("selected", l.bed.userData.tile.id === selectedId);
  showLabels();
  const b = pickables.find((p) => p.userData.tile.id === selectedId);
  if (!b) return;
  ring = new THREE.Mesh(new THREE.RingGeometry(1.15, 1.3, 32), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.85 }));
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.02;
  b.add(ring);
}

function pick(id) {
  selectedId = id;
  updateSelection();
  send("streamlit:setComponentValue", { value: { id, t: Date.now() }, dataType: "json" });
}

// Bingkai kamera menyesuaikan ukuran kebun dan lebar layar, supaya kebun tidak terpotong.
let view = { cx: 0, cy: 0, w: 10, h: 10 };
function fit() {
  camera.lookAt(controls.target);
  camera.updateMatrixWorld();
  const box = new THREE.Box3().setFromObject(world), p = new THREE.Vector3();
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
    p.set(x, y, z).applyMatrix4(camera.matrixWorldInverse);
    x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
  }
  view = { cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, w: x1 - x0, h: y1 - y0 };
  resize();
}
function resize() {
  const width = stage.clientWidth || window.innerWidth, aspect = width / HEIGHT;
  let h = view.h * 1.12 + 1.2;
  h = Math.max(h, (view.w * 1.08) / aspect);
  camera.left = view.cx - (h * aspect) / 2; camera.right = view.cx + (h * aspect) / 2;
  camera.top = view.cy + h / 2 + 0.3; camera.bottom = view.cy - h / 2 + 0.3;
  camera.updateProjectionMatrix();
  renderer.setSize(width, HEIGHT);
}
function showLabels() { // nama muncul saat disorot atau dipilih; ikon status selalu tampil
  for (const l of labels) {
    const id = l.bed.userData.tile.id;
    l.el.classList.toggle("show", id === selectedId || l.bed === hovered || l.el.matches(":hover"));
  }
}
window.addEventListener("resize", resize);

const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
let down = null, hovered = null;
renderer.domElement.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener("pointermove", (e) => {
  const h = hit(e);
  if (h !== hovered) { hovered = h; showLabels(); }
  renderer.domElement.style.cursor = hovered ? "pointer" : "";
});
renderer.domElement.addEventListener("pointerup", (e) => {
  if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return; // seret = putar, bukan klik
  const b = hit(e);
  if (b) pick(b.userData.tile.id);
});
function hit(e) {
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(mouse, camera);
  const h = ray.intersectObjects(pickables, true)[0];
  let o = h && h.object;
  while (o && !o.userData.tile) o = o.parent;
  return o || null;
}

const clock = new THREE.Clock(), v = new THREE.Vector3();
renderer.setAnimationLoop(() => {
  const t = clock.getElapsedTime();
  controls.update();
  for (const b of pickables) {
    const p = b.userData.plant;
    p.rotation.x = Math.sin(t * 1.3 + p.userData.phase) * 0.025;
    const lift = b === hovered || b.userData.tile.id === selectedId ? 0.08 : 0;
    b.position.y += (lift - b.position.y) * 0.15;
  }
  for (const s of sparkles) {
    const k = t * 1.2 + s.userData.phase;
    s.position.set(s.userData.base.x + Math.cos(k) * 0.6, s.userData.base.y + Math.sin(k * 1.7) * 0.3, s.userData.base.z + Math.sin(k) * 0.6);
    s.rotation.y = k * 2;
  }
  if (ring) ring.material.opacity = 0.55 + Math.sin(t * 3) * 0.3;
  renderer.render(scene, camera);
  const width = renderer.domElement.clientWidth;
  for (const l of labels) {
    v.copy(l.anchor).project(camera);
    l.el.style.left = `${(v.x * 0.5 + 0.5) * width}px`;
    l.el.style.top = `${(-v.y * 0.5 + 0.5) * HEIGHT}px`;
  }
});
