// Kebun 3D bergaya diorama cozy game untuk halaman Kebunku.
// Streamlit mengirim tanaman (tiles) dan tata letak (layout); kebun mengirim balik klik dan perubahan tata letak.
// Semua bentuk dibuat dari kode (low-poly), tanpa model atau gambar dari luar.
import * as THREE from "three";
import { OrbitControls } from "./three/OrbitControls.js";

// ?full: kebun memenuhi jendela (latar aplikasi React); tanpa itu tingginya tetap untuk Streamlit
const FULL = new URLSearchParams(location.search).has("full");
let HEIGHT = FULL ? window.innerHeight : 560;
if (FULL) document.body.classList.add("full");
const U = 1.2;        // ukuran satu blok tanah
const STEP = 0.32;    // tinggi satu undakan
const DEPTH = 1.5;    // kedalaman pulau di bawah permukaan
const INNER = 1.85;   // lebar dalam bedeng
const MAX_SIDE = 6;   // batas perluasan lewat tombol
const STATUS = {
  sehat: { color: "#2fa865", text: "Sehat", icon: "" },
  haus: { color: "#3a8fd6", text: "Perlu disiram", icon: "💧" },
  perlu_dicek: { color: "#e8890d", text: "Perlu dicek", icon: "!" },
  siap_panen: { color: "#8cba2e", text: "Siap panen", icon: "✨" },
};
// Harus sama dengan THEMES di airbloom/garden3d.py
const THEMES = {
  taman: { name: "🌿 Taman", decor: ["kolam", "bangku", "bambu", "pohon"] },
  teras: { name: "🪵 Teras Kayu", decor: ["rak", "meja", "peti", "pohon"] },
  jepang: { name: "⛩ Jepang", decor: ["kuil", "kolam", "sakura", "torii", "aula", "rumah", "zen", "lentera", "matsu", "bambu"] },
};
const DECOR_NAME = { kolam: "Kolam", bangku: "Bangku", bambu: "Bambu", pohon: "Pohon", rak: "Rak pot", meja: "Meja teh",
  peti: "Peti panen", kuil: "Pagoda", sakura: "Sakura", torii: "Lorong torii", aula: "Aula kuil", rumah: "Rumah teh",
  zen: "Taman batu", lentera: "Lentera batu", matsu: "Pinus bonsai" };
const TIMES = ["auto", "siang", "malam"];
const TIME_LABEL = { auto: "🕒 Otomatis", siang: "☀️ Siang", malam: "🌙 Malam" };
const LOOK = { // warna permukaan: tutup blok, jalan setapak, sisi pulau (atas → bawah), jumlah rumput per blok tepi
  taman: { cap: ["#a6cf4b", "#9bc846", "#b3d757", "#a2c94a"], path: ["#c3dc6a", "#bcd866"], side: ["#c4925f", "#6f4f33"], tufts: 6,
    flowers: ["#ffffff", "#ffd3e2", "#fff0a0", "#d8c8ff"] },
  teras: { cap: ["#c9925c", "#bd8550", "#d19d66", "#c48b55"], path: ["#d6a670", "#cf9f69"], side: ["#a9774c", "#4f3826"], tufts: 0, flowers: [] },
  jepang: { cap: ["#7fae4a", "#76a544", "#8ab852", "#82b04c"], path: ["#e6e1d6", "#dcd6c9", "#e2ddd1"], side: ["#a7aaa8", "#565b63"], tufts: 4,
    flowers: ["#ffffff", "#f7c6d4"] },
};

// ---------- Protokol komponen Streamlit (tanpa pustaka tambahan) ----------
const send = (type, extra) => window.parent.postMessage({ isStreamlitMessage: true, type, ...extra }, "*");
const emit = (value) => send("streamlit:setComponentValue", { value: { ...value, t: Date.now() }, dataType: "json" });
window.addEventListener("message", (ev) => {
  if (ev.data && ev.data.type === "streamlit:render") render(ev.data.args || {});
});
send("streamlit:componentReady", { apiVersion: 1 });
if (!FULL) send("streamlit:setFrameHeight", { height: HEIGHT });

// ---------- Renderer, kamera, cahaya ----------
const stage = document.getElementById("stage");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
stage.prepend(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200);
camera.position.set(14, 12.5, 14);
const controls = new OrbitControls(camera, renderer.domElement);
Object.assign(controls, { enableDamping: true, enablePan: false, enableZoom: false, minPolarAngle: 0.5, maxPolarAngle: 1.15, minZoom: 0.6, maxZoom: 3 });

const hemi = new THREE.HemisphereLight(0xfff3dc, 0x5e5038, 1.3);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xffe0b0, 2.7);
sun.position.set(-7, 15, 9);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.bias = -0.0006;
sun.shadow.normalBias = 0.02;
Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 60 });
scene.add(sun);
const fill = new THREE.DirectionalLight(0xc9dcff, 0.55);
fill.position.set(12, 6, -8);
scene.add(fill);
// Tiga lampu titik tetap (jumlah lampu yang berubah-ubah membuat shader dikompilasi ulang setiap kali kebun digambar)
const lampLights = [0, 1, 2].map(() => { const l = new THREE.PointLight(0xffb34d, 0, 3.8, 2); scene.add(l); return l; });

// ---------- Pembantu ----------
const mats = new Map();
function mat(hex, o = {}) {
  const key = `${hex}|${o.r ?? 0.85}|${!!o.flat}|${!!o.ds}|${o.op ?? 1}`;
  if (!mats.has(key)) {
    mats.set(key, new THREE.MeshStandardMaterial({
      color: hex, roughness: o.r ?? 0.85, flatShading: !!o.flat, side: o.ds ? THREE.DoubleSide : THREE.FrontSide,
      transparent: (o.op ?? 1) < 1, opacity: o.op ?? 1, depthWrite: (o.op ?? 1) >= 1,
    }));
  }
  return mats.get(key);
}
const LAMP = new THREE.MeshStandardMaterial({ color: "#fff1c4", emissive: "#ffbf55", emissiveIntensity: 1.4, roughness: 0.6 });
// Bahan yang menyala di malam hari: layar shoji dan lampion kertas merah
const SHOJI = new THREE.MeshStandardMaterial({ color: "#fbf3dd", emissive: "#ffcf7a", emissiveIntensity: 0, roughness: 0.9 });
const CHOCHIN = new THREE.MeshStandardMaterial({ color: "#d9412f", emissive: "#ff6a3d", emissiveIntensity: 0.15, roughness: 0.7 });
const WHITE = new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 0.9 });
function mesh(geo, hex, o = {}, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geo, hex && hex.isMaterial ? hex : mat(hex, o));
  m.position.set(x, y, z);
  m.castShadow = !o.noShadow;
  m.receiveShadow = true;
  return m;
}
const geos = new Map();
const cached = (key, make) => (geos.has(key) ? geos.get(key) : geos.set(key, make()).get(key));
function rng(seed) { // mulberry32: acak tapi selalu sama untuk kebun yang sama
  return () => {
    seed |= 0; seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const shade = (hex, toward, k) => "#" + new THREE.Color(hex).lerp(new THREE.Color(toward), k).getHexString();
const pickOf = (r, arr) => arr[Math.floor(r() * arr.length)];
const PI = Math.PI;

// Kotak bersudut bulat: persegi panjang ditarik dengan bevel.
function roundedBox(w, h, d, rad = 0.06) {
  return cached(`rb${w}|${h}|${d}|${rad}`, () => {
    const b = Math.min(rad, h / 2 - 0.002, w / 2 - 0.002, d / 2 - 0.002);
    const iw = w - 2 * b, id = d - 2 * b, cr = Math.min(b, iw / 2, id / 2) * 0.9;
    const x0 = -iw / 2, y0 = -id / 2, s = new THREE.Shape();
    s.moveTo(x0 + cr, y0); s.lineTo(x0 + iw - cr, y0); s.quadraticCurveTo(x0 + iw, y0, x0 + iw, y0 + cr);
    s.lineTo(x0 + iw, y0 + id - cr); s.quadraticCurveTo(x0 + iw, y0 + id, x0 + iw - cr, y0 + id);
    s.lineTo(x0 + cr, y0 + id); s.quadraticCurveTo(x0, y0 + id, x0, y0 + id - cr);
    s.lineTo(x0, y0 + cr); s.quadraticCurveTo(x0, y0, x0 + cr, y0);
    const g = new THREE.ExtrudeGeometry(s, { depth: h - 2 * b, bevelEnabled: true, bevelThickness: b, bevelSize: b, bevelSegments: 3, curveSegments: 3 });
    g.rotateX(-PI / 2);
    g.translate(0, -(h - 2 * b) / 2, 0);
    return g;
  });
}
// Daun: garis daun melengkung, ujungnya merunduk.
function leafGeo(len, wid, curl = 0.2) {
  return cached(`leaf${len}|${wid}|${curl}`, () => {
    const s = new THREE.Shape();
    s.moveTo(0, 0);
    s.bezierCurveTo(wid * 0.9, len * 0.12, wid, len * 0.62, 0, len);
    s.bezierCurveTo(-wid, len * 0.62, -wid * 0.9, len * 0.12, 0, 0);
    const g = new THREE.ShapeGeometry(s, 8);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const y = p.getY(i) / len, x = p.getX(i) / Math.max(wid, 1e-3);
      p.setZ(i, curl * len * y * y + 0.05 * len * x * x);
    }
    g.rotateX(PI / 2);
    g.computeVertexNormals();
    return g;
  });
}
// Gumpalan bersegi ala low-poly (tajuk pohon, semak, batu). Geometri milik sendiri: dibuang saat kebun digambar ulang.
function blob(radius, detail, r, hex, jitter = 0.18, o = {}) {
  const g = new THREE.IcosahedronGeometry(radius, detail);
  const p = g.attributes.position, seen = new Map();
  for (let i = 0; i < p.count; i++) {
    const k = `${p.getX(i).toFixed(3)},${p.getY(i).toFixed(3)},${p.getZ(i).toFixed(3)}`;
    if (!seen.has(k)) seen.set(k, 1 + (r() - 0.5) * 2 * jitter);
    const s = seen.get(k);
    p.setXYZ(i, p.getX(i) * s, p.getY(i) * s, p.getZ(i) * s);
  }
  g.computeVertexNormals();
  g.userData.own = true;
  return mesh(g, hex, { flat: true, r: 0.9, ...o });
}
const SPH = new THREE.SphereGeometry(1, 14, 10);
const SPH_LO = new THREE.SphereGeometry(1, 8, 6);
const CYL = new THREE.CylinderGeometry(1, 1, 1, 10);
const CYL6 = new THREE.CylinderGeometry(1, 1, 1, 6);
const TUFT = (() => { const g = new THREE.ConeGeometry(0.06, 0.22, 4); g.translate(0, 0.11, 0); return g; })();
const POT = new THREE.LatheGeometry([[0, 0], [0.4, 0], [0.44, 0.04], [0.53, 0.56], [0.62, 0.58], [0.64, 0.7], [0.58, 0.73], [0.52, 0.68], [0.48, 0.62], [0, 0.62]].map(([x, y]) => new THREE.Vector2(x, y)), 22);
const HIT_GEO = new THREE.BoxGeometry(2.4, 2.2, 2.4);
const HIT_MAT = new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false });
const RING_GEO = new THREE.RingGeometry(1.42, 1.56, 40);
const glowTex = (() => {
  const c = document.createElement("canvas"); c.width = c.height = 64;
  const x = c.getContext("2d"), gr = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  gr.addColorStop(0, "rgba(255,240,190,1)"); gr.addColorStop(0.35, "rgba(255,200,110,.55)"); gr.addColorStop(1, "rgba(255,180,80,0)");
  x.fillStyle = gr; x.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
})();
function glow(scale, color = "#ffd27a") {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  s.scale.setScalar(scale);
  return s;
}
function instanced(geo, material, list) {
  const im = new THREE.InstancedMesh(geo, material, Math.max(1, list.length));
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), p = new THREE.Vector3(), s = new THREE.Vector3();
  list.forEach((it, i) => {
    e.set(it.rx || 0, it.ry || 0, it.rz || 0);
    m4.compose(p.set(...it.p), q.setFromEuler(e), s.set(...(it.s || [1, 1, 1])));
    im.setMatrixAt(i, m4);
    im.setColorAt(i, new THREE.Color(it.c || "#ffffff"));
  });
  im.count = list.length;
  im.castShadow = im.receiveShadow = true;
  return im;
}

// ---------- Tanaman ----------
function addLeaf(parent, geo, color, angle, tilt, y = 0, r0 = 0) {
  const pivot = new THREE.Group();
  pivot.rotation.y = angle;
  pivot.position.y = y;
  const m = mesh(geo, color, { ds: true, r: 0.7 });
  m.rotation.x = -tilt;
  m.position.z = r0;
  pivot.add(m);
  parent.add(pivot);
  return m;
}
function canopy(g, c, r, size, h, n = 9) {
  const stem = mesh(CYL, "#7a5a3a", {}, 0, h * 0.3, 0); stem.scale.set(0.045, h * 0.6, 0.045); g.add(stem);
  for (let i = 0; i < n; i++) {
    const a = (i / n) * PI * 2 + r(), top = i < 3;
    const d = top ? r() * 0.12 : size * (0.5 + r() * 0.35);
    const b = mesh(SPH, c.leaf(i), { r: 0.8 }, Math.cos(a) * d, h * (top ? 0.95 + r() * 0.15 : 0.5 + r() * 0.35), Math.sin(a) * d);
    const k = size * (top ? 0.5 : 0.38 + r() * 0.18);
    b.scale.set(k, k * 0.85, k);
    g.add(b);
  }
}
function fruitsOn(g, r, rec, h, spread, n) {
  for (let i = 0; i < n; i++) {
    const a = (i / n) * PI * 2 + r() * 0.7, d = spread * (0.92 + r() * 0.2), y = h * (0.42 + r() * 0.45);
    const x = Math.cos(a) * d, z = Math.sin(a) * d, fs = rec.fs || 0.1;
    if (rec.shape === "chili") {
      const f = mesh(cached(`chili${fs}`, () => new THREE.CapsuleGeometry(fs * 0.38, fs * 2.4, 4, 8)), rec.fruit, { r: 0.35 }, x, y - fs, z);
      f.rotation.set((r() - 0.5) * 0.5, 0, (r() - 0.5) * 0.5); g.add(f);
    } else if (rec.shape === "long") {
      const f = mesh(cached(`long${fs}`, () => new THREE.CapsuleGeometry(fs * 0.55, fs * 2.6, 4, 8)), rec.fruit, { r: 0.4 }, x, y - fs, z);
      f.rotation.z = (r() - 0.5) * 0.7; g.add(f);
    } else if (rec.shape === "berry") {
      const f = mesh(cached(`berry${fs}`, () => new THREE.ConeGeometry(fs, fs * 1.6, 10)), rec.fruit, { r: 0.35 }, x, y, z);
      f.rotation.x = PI; g.add(f);
    } else {
      const f = mesh(SPH, rec.fruit, { r: 0.32 }, x, y, z);
      f.scale.set(fs, fs * 0.85, fs); g.add(f);
      g.add(mesh(cached(`calyx${fs}`, () => new THREE.ConeGeometry(fs * 0.45, fs * 0.3, 5)), "#4e8a35", {}, x, y + fs * 0.85, z));
    }
  }
}
function flowersOn(g, r, hex, h, spread, n) {
  for (let i = 0; i < n; i++) {
    const a = r() * PI * 2, d = spread * (0.7 + r() * 0.35), y = h * (0.55 + r() * 0.5);
    const f = new THREE.Group(); f.position.set(Math.cos(a) * d, y, Math.sin(a) * d);
    f.rotation.set(r() - 0.5, r() * 3, r() - 0.5);
    for (let k = 0; k < 5; k++) {
      const p = mesh(SPH_LO, hex, { r: 0.6 }, Math.cos((k / 5) * PI * 2) * 0.06, 0, Math.sin((k / 5) * PI * 2) * 0.06);
      p.scale.set(0.055, 0.02, 0.04); p.rotation.y = -(k / 5) * PI * 2; f.add(p);
    }
    const eye = mesh(SPH_LO, "#ffd65a", {}, 0, 0.012, 0); eye.scale.setScalar(0.028); f.add(eye);
    g.add(f);
  }
}

// Resep per tanaman; yang tidak tercantum memakai resep kelompoknya.
const R = {
  cabai: { form: "bush", leaf: "#4f9a3f", fruit: "#e2392d", shape: "chili", n: 10, fs: 0.1 },
  tomat: { form: "bush", leaf: "#5aa046", fruit: "#e8452f", n: 7, fs: 0.14, h: 1.1, size: 0.6 },
  terong: { form: "bush", leaf: "#5c8f45", fruit: "#6b3a8c", shape: "long", n: 4, fs: 0.12 },
  mentimun: { form: "trellis", leaf: "#5fa548", fruit: "#3f7a34", shape: "long", fs: 0.09 },
  "kacang-panjang": { form: "trellis", leaf: "#64a84a", fruit: "#8cc455", shape: "long", fs: 0.05 },
  jagung: { form: "corn", leaf: "#78b04c" },
  stroberi: { form: "rosette", leaf: "#4f9a3f", fruit: "#e8364a", shape: "berry", n: 6, fs: 0.07, len: 0.42, wid: 0.2 },
  kentang: { form: "bush", leaf: "#6aa64e", flower: "#f4f0ff", size: 0.55 },
  bayam: { form: "rosette", leaf: "#3f8f3a", len: 0.6, wid: 0.22 },
  kangkung: { form: "rosette", leaf: "#5bac45", len: 0.7, wid: 0.12, tilt: 0.55 },
  "sawi-hijau": { form: "rosette", leaf: "#6cb84e", len: 0.62, wid: 0.25, tilt: 1.0 },
  selada: { form: "rosette", leaf: "#9fd56a", len: 0.5, wid: 0.3, tilt: 0.9, leaves: 14 },
  pakcoy: { form: "rosette", leaf: "#7cc35a", len: 0.6, wid: 0.24, tilt: 1.15 },
  kemangi: { form: "bush", leaf: "#4c9a45", size: 0.45, h: 0.7, flower: "#efe6fb" },
  mint: { form: "bush", leaf: "#68b85a", size: 0.42, h: 0.55 },
  serai: { form: "blades", leaf: "#8cbf5a", len: 1.5, wid: 0.05 },
  "daun-bawang": { form: "blades", leaf: "#5fae4e", len: 1.0, wid: 0.04 },
  jahe: { form: "blades", leaf: "#5ea04a", len: 1.0, wid: 0.09 },
  kunyit: { form: "rosette", leaf: "#5aa24c", len: 0.85, wid: 0.2, tilt: 1.2 },
  seledri: { form: "rosette", leaf: "#5daa48", len: 0.55, wid: 0.16, tilt: 1.1 },
  "lidah-mertua": { form: "sword", leaf: "#3f7d3b", edge: "#cfc45a", pot: true },
  "lidah-buaya": { form: "rosette", leaf: "#82b08c", len: 0.6, wid: 0.1, tilt: 1.0, pot: true },
  "sirih-gading": { form: "trail", leaf: "#7cbc4c", pot: true },
  monstera: { form: "bigleaf", leaf: "#2f7d3a", pot: true },
  keladi: { form: "bigleaf", leaf: "#d96a86", pot: true },
  zamioculcas: { form: "blades", leaf: "#2e6e32", len: 0.9, wid: 0.12, pot: true },
  puring: { form: "bush", leaf: "#d9902e", leaf2: "#b8432f", pot: true, size: 0.45, h: 0.75 },
  "tapak-dara": { form: "bush", leaf: "#4f9a3f", flower: "#f08bb4", pot: true, size: 0.42, h: 0.6 },
  "lili-paris": { form: "blades", leaf: "#a9d27a", len: 0.7, wid: 0.06, pot: true },
  "kembang-sepatu": { form: "bush", leaf: "#3f8a3a", flower: "#e2384a", pot: true, size: 0.48, h: 0.85 },
  bugenvil: { form: "bush", leaf: "#4f8f3a", flower: "#d6338f", pot: true, size: 0.5 },
};
const BY_GROUP = {
  sayur_daun: { form: "rosette", leaf: "#5aaa48" }, sayur_buah: { form: "bush", leaf: "#55a044", fruit: "#e2392d" },
  herba: { form: "bush", leaf: "#5aa24c", size: 0.42, h: 0.6 }, hias: { form: "bush", leaf: "#4a9a48", pot: true },
  umbi: { form: "bush", leaf: "#6aa64e" }, buah: { form: "bush", leaf: "#55a044", fruit: "#f0a020" },
  lainnya: { form: "bush", leaf: "#6aa64e" },
};
const recipe = (t) => R[t.plant_id] || BY_GROUP[t.group] || BY_GROUP.lainnya;

function buildPlant(tile) {
  const rec = recipe(tile);
  const r = rng(tile.id * 9973 + 7);
  const sick = tile.status === "perlu_dicek", thirsty = tile.status === "haus";
  const c = { // warna daun menurut status: dicek → sebagian kuning, haus → pucat
    leaf: (i) => {
      let base = rec.leaf2 && i % 2 ? rec.leaf2 : rec.leaf;
      base = shade(base, i % 2 ? "#ffffff" : "#1f3d1a", 0.08);
      if (sick && i % 3 === 0) base = "#d8c254";
      if (thirsty) base = shade(base, "#b59a5e", 0.42);
      return base;
    },
  };
  const g = new THREE.Group();
  const h = rec.h || 0.9, size = rec.size || 0.5;
  switch (rec.form) {
    case "rosette": {
      const n = rec.leaves || 11;
      for (let i = 0; i < n; i++) {
        const len = +((rec.len || 0.55) * (0.75 + r() * 0.4)).toFixed(2);
        addLeaf(g, leafGeo(len, rec.wid || 0.2, 0.25), c.leaf(i), (i / n) * PI * 2 + r() * 0.4, (rec.tilt ?? 0.75) + r() * 0.3, 0.02 + (i % 3) * 0.03);
      }
      for (let i = 0; i < 5; i++) addLeaf(g, leafGeo(0.32, (rec.wid || 0.2) * 0.8, 0.15), c.leaf(i + 1), (i / 5) * PI * 2, 1.25, 0.06);
      break;
    }
    case "blades":
      for (let i = 0; i < 16; i++) addLeaf(g, leafGeo(rec.len || 1.2, rec.wid || 0.05, 0.25), c.leaf(i), r() * PI * 2, 1.2 + r() * 0.3, 0, 0.02);
      break;
    case "sword":
      for (let i = 0; i < 8; i++) {
        const len = +(0.95 + r() * 0.35).toFixed(2);
        addLeaf(g, leafGeo(len, 0.13, 0.04), i % 3 ? c.leaf(i) : shade(rec.leaf, rec.edge, 0.35), r() * PI * 2, 1.38 + r() * 0.12, 0, 0.04);
      }
      break;
    case "bigleaf":
      for (let i = 0; i < 6; i++) {
        const p = new THREE.Group(); p.rotation.y = (i / 6) * PI * 2 + r();
        const stem = mesh(CYL, "#557f3c", {}, 0, 0.42, 0.14); stem.scale.set(0.025, 0.85, 0.025); stem.rotation.x = 0.35; p.add(stem);
        const lf = mesh(leafGeo(0.75, 0.42, 0.18), c.leaf(i), { ds: true, r: 0.6 }, 0, 0.82, 0.24); lf.rotation.x = -0.35; p.add(lf);
        g.add(p);
      }
      break;
    case "trail":
      for (let i = 0; i < 8; i++) addLeaf(g, leafGeo(0.32, 0.18, 0.1), c.leaf(i), (i / 8) * PI * 2, 0.9, 0.02);
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * PI * 2 + r() * 0.3;
        for (let k = 0; k < 5; k++) addLeaf(g, leafGeo(0.18, 0.12, 0.05), c.leaf(k), a, -0.6, -0.08 - k * 0.16, 0.58 + k * 0.02);
      }
      break;
    case "corn": {
      const stalk = mesh(CYL, "#8cbf5a", {}, 0, 0.95, 0); stalk.scale.set(0.055, 1.9, 0.055); g.add(stalk);
      for (let i = 0; i < 8; i++) addLeaf(g, leafGeo(0.75, 0.07, 0.45), c.leaf(i), i * 2.4, 0.6, 0.25 + i * 0.2);
      if (tile.growth >= 0.7) { const cob = mesh(SPH, "#f2c84b", { r: 0.6 }, 0.11, 1.0, 0); cob.scale.set(0.09, 0.24, 0.09); g.add(cob); }
      break;
    }
    case "trellis": {
      for (const x of [-0.45, 0.45]) { const p = mesh(CYL, "#b98a5a", {}, x, 0.85, 0); p.scale.set(0.03, 1.7, 0.03); g.add(p); }
      const bar = mesh(CYL, "#b98a5a", {}, 0, 1.6, 0); bar.scale.set(0.025, 0.95, 0.025); bar.rotation.z = PI / 2; g.add(bar);
      for (let i = 0; i < 20; i++) addLeaf(g, leafGeo(0.2, 0.13, 0.08), c.leaf(i), r() * PI * 2, 0.3 + r() * 0.8, 0.15 + r() * 1.35, 0.02);
      break;
    }
    default: canopy(g, c, r, size, h);
  }
  const grown = tile.growth >= 0.7 || tile.status === "siap_panen";
  if (grown && rec.fruit) {
    if (rec.form === "rosette") fruitsOn(g, r, rec, 0.35, 0.42, rec.n || 5);
    else if (rec.form === "trellis") fruitsOn(g, r, rec, 1.7, 0.32, 7);
    else if (rec.form !== "corn") fruitsOn(g, r, rec, h, size * 1.02, rec.n || 6);
  }
  if (grown && rec.flower) flowersOn(g, r, rec.flower, h, size * 0.95, 9);
  if (thirsty) g.rotation.z = 0.08; // sedikit layu
  g.scale.setScalar(tile.growth * 1.85);
  return g;
}

// ---------- Wadah: bedeng bata, bak kayu, pot ----------
function brickRing(out, cx, cz, inner, courses, rand) {
  const bw = 0.32, bh = 0.15, bd = 0.2, gap = 0.016, L = inner + bd;
  for (let k = 0; k < courses; k++) {
    const y = bh / 2 + k * (bh + gap), shift = k % 2 ? (bw + gap) / 2 : 0;
    for (let side = 0; side < 4; side++) {
      const n = Math.round(L / (bw + gap)) + 1;
      for (let i = 0; i < n; i++) {
        const s = -L / 2 + bw / 2 + i * (bw + gap) - shift;
        if (s - bw / 2 < -L / 2 - 0.01 || s + bw / 2 > L / 2 + 0.01) continue;
        const o = inner / 2 + bd / 2;
        const [x, z, ry] = [[s, -o, 0], [o, s, PI / 2], [-s, o, 0], [-o, -s, PI / 2]][side];
        out.push({ p: [cx + x, y, cz + z], ry, c: pickOf(rand, ["#c97f58", "#bb714d", "#d28c63", "#c27752"]) });
      }
    }
  }
  return courses * (bh + gap);
}
function capRing(g, inner, y, color) {
  const L = inner + 0.44;
  for (const [x, z, ry] of [[0, -(inner / 2 + 0.1), 0], [0, inner / 2 + 0.1, 0], [-(inner / 2 + 0.1), 0, PI / 2], [inner / 2 + 0.1, 0, PI / 2]]) {
    const c = mesh(roundedBox(L, 0.08, 0.26, 0.035), color, {}, x, y + 0.04, z); c.rotation.y = ry; g.add(c);
  }
}
function soil(g, top, size, rand) {
  g.add(mesh(roundedBox(size + 0.02, 0.1, size + 0.02, 0.04), "#6b4a32", {}, 0, top - 0.07, 0));
  for (let i = 0; i < 10; i++) {
    const s = mesh(SPH_LO, "#5c3f2a", { flat: true }, (rand() - 0.5) * size * 0.85, top - 0.02, (rand() - 0.5) * size * 0.85);
    s.scale.set(0.08, 0.04, 0.07); g.add(s);
  }
  return top - 0.02;
}
function woodBox(g, color, rand) {
  const L = INNER + 0.3, t = 0.15, h = 0.46;
  for (const [x, z, ry] of [[0, -(L / 2 - t / 2), 0], [0, L / 2 - t / 2, 0], [-(L / 2 - t / 2), 0, PI / 2], [L / 2 - t / 2, 0, PI / 2]]) {
    for (let k = 0; k < 2; k++) { // dua papan bertumpuk per sisi
      const p = mesh(roundedBox(L - 0.02, h / 2 - 0.012, t, 0.025), shade(color, k ? "#000000" : "#ffffff", 0.04 + rand() * 0.05), {}, x, h / 4 + (k * h) / 2, z);
      p.rotation.y = ry; g.add(p);
    }
  }
  for (const [x, z] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) g.add(mesh(roundedBox(0.18, h + 0.06, 0.18, 0.03), shade(color, "#000000", 0.18), {}, x * (L / 2 - 0.07), (h + 0.06) / 2, z * (L / 2 - 0.07)));
  return soil(g, h - 0.02, L - 2 * t, rand);
}
function bed(g, bricks, rand, theme) {
  if (theme === "teras") return woodBox(g, "#c18a58", rand);
  if (theme === "jepang") return woodBox(g, "#7d5538", rand);
  const top = brickRing(bricks, g.position.x, g.position.z, INNER, 2, rand);
  capRing(g, INNER, top, "#dba27c");
  return soil(g, top, INNER, rand);
}
function potOn(g, rand, theme) {
  if (theme === "taman") g.add(mesh(roundedBox(1.5, 0.08, 1.5, 0.04), "#e5dccb", {}, 0, 0.04, 0));
  if (theme === "jepang") { const base = mesh(CYL, "#d9d4c8", {}, 0, 0.03, 0); base.scale.set(0.85, 0.06, 0.85); g.add(base); }
  const saucer = mesh(CYL, theme === "jepang" ? "#3c4f6b" : "#c56f4c", {}, 0, 0.12, 0); saucer.scale.set(0.5, 0.06, 0.5); g.add(saucer);
  g.add(mesh(POT, theme === "jepang" ? "#4d6a8f" : "#d57d56", { r: theme === "jepang" ? 0.35 : 0.75 }, 0, 0.14, 0));
  const s = mesh(CYL, "#5e4029", {}, 0, 0.75, 0); s.scale.set(0.49, 0.03, 0.49); g.add(s);
  if (theme === "taman") for (let k = 0; k < 8; k++) {
    const a = rand() * 6, d = 0.85 + rand() * 0.3;
    const tf = mesh(TUFT, pickOf(rand, ["#9fcd47", "#8abf3f", "#bddd5e"]), {}, Math.cos(a) * d, 0, Math.sin(a) * d);
    tf.rotation.set((rand() - 0.5) * 0.5, rand() * 6, (rand() - 0.5) * 0.5); g.add(tf);
  }
  return 0.76;
}
function smallPot(parent, x, y, z, r, s = 0.36, color = "#d57d56") {
  const g = new THREE.Group(); g.position.set(x, y, z); g.scale.setScalar(s); parent.add(g);
  g.add(mesh(POT, color, { r: 0.75 }));
  const kind = r();
  if (kind < 0.4) { const b = blob(0.38, 1, r, pickOf(r, ["#5f9e3e", "#6fae48", "#4f8c35"])); b.position.y = 0.95; g.add(b); }
  else if (kind < 0.7) for (let i = 0; i < 7; i++) addLeaf(g, leafGeo(0.7, 0.12, 0.05), "#3f7d3b", r() * 6, 1.3 + r() * 0.2, 0.6, 0.05);
  else { const b = blob(0.32, 1, r, "#5aa046"); b.position.y = 0.9; g.add(b); flowersOn(g, r, pickOf(r, ["#f08bb4", "#ffd65a", "#ffffff"]), 1.0, 0.3, 4); }
  return g;
}

// ---------- Properti dan hiasan ----------
function lantern(parent, x, y, z, ctx) {
  if (ctx.theme === "jepang") return toro(parent, x, y, z, ctx, 1.15);
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = PI / 4;
  const stone = "#bdb5a6";
  g.add(mesh(roundedBox(0.36, 0.1, 0.36, 0.03), shade(stone, "#000000", 0.1), {}, 0, 0.05, 0));
  g.add(mesh(roundedBox(0.15, 0.34, 0.15, 0.03), stone, {}, 0, 0.27, 0));
  g.add(mesh(roundedBox(0.34, 0.06, 0.34, 0.02), stone, {}, 0, 0.47, 0));
  g.add(mesh(roundedBox(0.24, 0.2, 0.24, 0.03), LAMP, { noShadow: true }, 0, 0.6, 0));
  const roof = mesh(cached("lroof", () => new THREE.ConeGeometry(0.3, 0.2, 4)), shade(stone, "#000000", 0.15), { flat: true }, 0, 0.8, 0); roof.rotation.y = PI / 4; g.add(roof);
  const knob = mesh(SPH_LO, stone, {}, 0, 0.93, 0); knob.scale.setScalar(0.05); g.add(knob);
  const gl = glow(1.6); gl.position.y = 0.6; g.add(gl); ctx.glows.push(gl);
  const anchor = new THREE.Object3D(); anchor.position.y = 0.6; g.add(anchor); ctx.lamps.push(anchor);
  parent.add(g);
}
function bamboo(parent, x, y, z, r) {
  for (let i = 0; i < 4; i++) {
    const stalk = new THREE.Group(); stalk.position.set(x + (r() - 0.5) * 0.45, y, z + (r() - 0.5) * 0.45); parent.add(stalk);
    const hh = 1.6 + r() * 0.9, seg = 0.32;
    for (let k = 0; k * seg < hh; k++) {
      const s = mesh(CYL, k % 2 ? "#8fae47" : "#9dbc52", {}, 0, k * seg + seg / 2, 0); s.scale.set(0.05, seg - 0.02, 0.05); stalk.add(s);
      const ring = mesh(CYL, "#7d9a3c", {}, 0, (k + 1) * seg, 0); ring.scale.set(0.058, 0.025, 0.058); stalk.add(ring);
    }
    for (let k = 0; k < 6; k++) addLeaf(stalk, leafGeo(0.34, 0.06, 0.2), "#7fae46", r() * 6, 0.25, hh - 0.5 + k * 0.1);
  }
}
function bush(parent, x, y, z, r) {
  for (let i = 0; i < 3; i++) {
    const b = blob(0.24 + r() * 0.12, 1, r, pickOf(r, ["#6fae48", "#7cbb52", "#62a242"]), 0.12);
    b.position.set(x + (r() - 0.5) * 0.45, y + 0.18 + r() * 0.1, z + (r() - 0.5) * 0.45); parent.add(b);
  }
}
function rocks(parent, x, y, z, r, moss = false) {
  for (let i = 0; i < 3; i++) {
    const s = blob(0.2 + r() * 0.12, 0, r, pickOf(r, ["#cfc6b6", "#bdb3a2", "#d9d1c3"]), 0.25);
    s.position.set(x + (r() - 0.5) * 0.5, y + 0.05, z + (r() - 0.5) * 0.5);
    s.scale.set(1, 0.55 + r() * 0.3, 0.9); s.rotation.y = r() * 3; parent.add(s);
    if (moss) { const m = blob(0.16, 0, r, "#7fae4a", 0.2); m.position.copy(s.position); m.position.y += 0.08; m.scale.set(1, 0.35, 1); parent.add(m); }
  }
}
function tree(parent, x, y, z, r, kind = "hijau", s = 1) {
  const g = new THREE.Group(); g.position.set(x, y, z); g.scale.setScalar(s); g.rotation.y = r() * 6; parent.add(g);
  if (kind === "sakura" || kind === "matsu" || kind === "momiji") { // batang bercabang dengan gumpalan daun di ujung dahan
    const bark = kind === "sakura" ? "#5e3a2e" : kind === "momiji" ? "#5a4032" : "#6a4a35";
    const limb = cached("limb", () => new THREE.CylinderGeometry(0.7, 1, 1, 6));
    const branch = (a, b, rad) => {
      const m = mesh(limb, bark, { flat: true });
      m.position.copy(a).add(b).multiplyScalar(0.5);
      m.scale.set(rad, a.distanceTo(b), rad);
      m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
      g.add(m);
      return b;
    };
    const lean = kind === "matsu" ? 0.3 : 0.12;
    const mid = branch(new THREE.Vector3(0, 0, 0), new THREE.Vector3(lean, 0.55, 0.04), 0.13);
    const top = branch(mid, new THREE.Vector3(lean * 0.4, 0.95, -0.05), 0.09);
    const n = kind === "matsu" ? 4 : 5, tips = [top.clone().add(new THREE.Vector3(0, 0.3, 0))];
    for (let k = 0; k < n; k++) {
      const from = k % 2 ? mid : top, a = (k / n) * PI * 2 + r() * 0.6, len = 0.4 + r() * 0.3;
      tips.push(branch(from, from.clone().add(new THREE.Vector3(Math.cos(a) * len, 0.15 + r() * 0.3, Math.sin(a) * len)), 0.05));
    }
    const cols = { sakura: ["#f4b6c8", "#f7c6d4", "#ec9fb8", "#fadbe4"], momiji: ["#c8412f", "#d9573a", "#b83a2c", "#e0703f"],
      matsu: ["#3e6f3a", "#47803f", "#4f8a46"] }[kind];
    for (const tp of tips) {
      for (let j = 0; j < (kind === "matsu" ? 1 : 2); j++) {
        const b = blob(kind === "matsu" ? 0.3 + r() * 0.08 : 0.27 + r() * 0.13, 1, r, pickOf(r, cols), kind === "matsu" ? 0.1 : 0.16);
        b.position.copy(tp).add(new THREE.Vector3((r() - 0.5) * 0.25, 0.08 + r() * 0.1, (r() - 0.5) * 0.25));
        if (kind === "matsu") b.scale.set(1.3, 0.42, 1.3);
        g.add(b);
      }
    }
    return g;
  }
  g.add(mesh(cached("trunk", () => new THREE.CylinderGeometry(0.07, 0.13, 1, 6)), "#7a5236", { flat: true }, 0, 0.5, 0));
  if (kind === "pinus") {
    for (let k = 0; k < 4; k++) {
      const c = mesh(cached(`pine${k}`, () => new THREE.ConeGeometry(0.55 - k * 0.11, 0.6, 7)), pickOf(r, ["#3f7a45", "#4a8a4e"]), { flat: true }, 0, 0.75 + k * 0.33, 0);
      c.rotation.y = r(); g.add(c);
    }
    return g;
  }
  const cols = { hijau: ["#5f9e3e", "#6fae48", "#4f8c35"], oranye: ["#e89a3c", "#f0b24a", "#d9852e"] }[kind] || ["#5f9e3e", "#6fae48", "#4f8c35"];
  for (let k = 0; k < 3; k++) {
    const a = (k / 3) * PI * 2 + r(), d = k === 0 ? 0 : 0.28 + r() * 0.15;
    const b = blob(0.36 + r() * 0.16, 1, r, pickOf(r, cols), 0.14);
    b.position.set(Math.cos(a) * d, 1.05 + r() * 0.35 + (k === 0 ? 0.25 : 0), Math.sin(a) * d); g.add(b);
  }
  return g;
}
function bench(parent, x, y, z) {
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = PI / 4;
  g.add(mesh(roundedBox(1.0, 0.07, 0.34, 0.03), "#c99766", {}, 0, 0.36, 0));
  for (const s of [-0.4, 0.4]) g.add(mesh(roundedBox(0.08, 0.34, 0.3, 0.02), "#a87a4f", {}, s, 0.17, 0));
  parent.add(g);
}
function pond(g, bricks, rand) {
  const top = brickRing(bricks, g.position.x, g.position.z, INNER, 2, rand);
  capRing(g, INNER, top, "#dba27c");
  g.add(mesh(roundedBox(INNER, 0.06, INNER, 0.03), "#3e6f6a", {}, 0, 0.04, 0));
  g.add(mesh(roundedBox(INNER + 0.02, 0.04, INNER + 0.02, 0.02), "#73c2bd", { r: 0.12, op: 0.82, noShadow: true }, 0, top - 0.1, 0));
  for (let i = 0; i < 4; i++) {
    const pad = mesh(cached("pad", () => new THREE.CircleGeometry(0.19, 14, 0.4, PI * 2 - 0.5)), "#6fb04a", { ds: true }, (rand() - 0.5) * 1.3, top - 0.07, (rand() - 0.5) * 1.3);
    pad.rotation.set(-PI / 2, 0, rand() * 6); g.add(pad);
  }
  const lotus = new THREE.Group(); lotus.position.set(0.35, top - 0.06, -0.3);
  for (let k = 0; k < 7; k++) {
    const p = mesh(SPH, k % 2 ? "#f4a3b8" : "#ec8aa5", { r: 0.5 }, Math.cos(k) * 0.06, 0.07, Math.sin(k) * 0.06);
    p.scale.set(0.05, 0.11, 0.035); p.rotation.set(Math.sin(k) * 0.5, k, Math.cos(k) * 0.5); lotus.add(p);
  }
  g.add(lotus);
  for (let i = 0; i < 4; i++) {
    const x = -0.7 + (i % 2) * 0.15, z = 0.55 + (i > 1 ? 0.15 : 0);
    const st = mesh(CYL, "#7d9c45", {}, x, top + 0.3, z); st.scale.set(0.015, 0.8, 0.015); g.add(st);
    g.add(mesh(cached("cattail", () => new THREE.CapsuleGeometry(0.035, 0.14, 4, 8)), "#8a5a33", { r: 0.7 }, x, top + 0.55 + i * 0.04, z));
  }
}
function koiPond(g, r, ctx) { // kolam koi bertepi batu berlumut, jembatan merah, shishi-odoshi, dan ikan yang berenang
  g.add(mesh(roundedBox(INNER + 0.1, 0.05, INNER + 0.1, 0.03), "#2f5d63", {}, 0, 0.03, 0));
  g.add(mesh(roundedBox(INNER + 0.2, 0.04, INNER + 0.2, 0.02), "#6fbfc0", { r: 0.1, op: 0.8, noShadow: true }, 0, 0.12, 0));
  for (let i = 0; i < 24; i++) {
    const t = i / 24, side = Math.floor(t * 4), f = ((t * 4) % 1) - 0.5, e = INNER / 2 + 0.12;
    const [x, z] = [[f * 2 * e, -e], [e, f * 2 * e], [-f * 2 * e, e], [-e, -f * 2 * e]][side];
    const s = blob(0.17 + r() * 0.08, 0, r, pickOf(r, ["#a9a59c", "#bab5aa", "#9b978f"]), 0.25); s.position.set(x, 0.1, z); s.scale.y = 0.7; g.add(s);
    if (i % 3 === 0) { const m = blob(0.14, 0, r, "#6f9e45", 0.2); m.position.set(x, 0.2, z); m.scale.set(1, 0.3, 1); g.add(m); }
  }
  for (let i = 0; i < 3; i++) {
    const pad = mesh(cached("pad", () => new THREE.CircleGeometry(0.19, 14, 0.4, PI * 2 - 0.5)), "#6fb04a", { ds: true }, -0.5 + r() * 0.3, 0.15, (i - 1) * 0.5);
    pad.rotation.set(-PI / 2, 0, r() * 6); g.add(pad);
  }
  const red = "#c8402f";
  for (let i = -5; i <= 5; i++) { // jembatan melengkung
    const t = i / 5, y = 0.2 + 0.32 * Math.cos((t * PI) / 2);
    const p = mesh(roundedBox(0.18, 0.05, 0.6, 0.015), "#a46f45", {}, t * 1.05, y, 0.35); p.rotation.z = -Math.sin((t * PI) / 2) * 0.45; g.add(p);
    if (i % 2 === 0) for (const zz of [0.07, 0.63]) { const post = mesh(CYL, red, {}, t * 1.05, y + 0.14, zz); post.scale.set(0.025, 0.28, 0.025); g.add(post); }
  }
  for (const zz of [0.07, 0.63]) for (let i = -5; i < 5; i++) {
    const a = i / 5, b = (i + 1) / 5, ya = 0.48 + 0.32 * Math.cos((a * PI) / 2), yb = 0.48 + 0.32 * Math.cos((b * PI) / 2);
    const rail = mesh(CYL, red, {}, ((a + b) / 2) * 1.05, (ya + yb) / 2, zz); rail.scale.set(0.02, Math.hypot(1.05 / 5, yb - ya), 0.02);
    rail.rotation.z = PI / 2 + Math.atan2(yb - ya, 1.05 / 5); g.add(rail);
  }
  for (const [x, z] of [[-0.55, -0.45], [-0.3, -0.72], [-0.75, -0.2]]) { // batu pijakan di atas air
    const st = mesh(roundedBox(0.24, 0.06, 0.2, 0.025), "#8d9095", {}, x, 0.15, z); st.rotation.y = r(); g.add(st);
  }
  for (let i = 0; i < 7; i++) addLeaf(g, leafGeo(0.42, 0.035, 0.1), "#5b9a45", r() * 6, 0.2 + r() * 0.3, 0.12, 0).parent.position.set(-0.72, 0.12, 0.72);
  for (let i = 0; i < 3; i++) { const fl = mesh(SPH_LO, "#7b5cc4", { r: 0.6 }, -0.72 + (r() - 0.5) * 0.2, 0.5 + r() * 0.1, 0.72 + (r() - 0.5) * 0.2); fl.scale.set(0.05, 0.035, 0.05); g.add(fl); }
  const sh = new THREE.Group(); sh.position.set(0.72, 0.12, -0.72); sh.rotation.y = PI / 4; g.add(sh); // shishi-odoshi
  for (const z of [-0.07, 0.07]) { const p = mesh(CYL, "#a3b85a", {}, 0, 0.17, z); p.scale.set(0.022, 0.34, 0.022); sh.add(p); }
  const pivot = new THREE.Group(); pivot.position.y = 0.28; sh.add(pivot);
  const tube = mesh(CYL, "#b2c467", {}, 0.08, 0, 0); tube.scale.set(0.038, 0.55, 0.038); tube.rotation.z = PI / 2; pivot.add(tube);
  const feedPost = mesh(CYL, "#93a84e", {}, 0.42, 0.25, 0); feedPost.scale.set(0.025, 0.5, 0.025); sh.add(feedPost);
  const feed = mesh(CYL, "#a3b85a", {}, 0.33, 0.47, 0); feed.scale.set(0.02, 0.22, 0.02); feed.rotation.z = 1.2; sh.add(feed);
  pivot.userData.phase = r() * 4; ctx.shishi.push(pivot);
  for (let i = 0; i < 4; i++) { // ikan koi berenang melingkar (lihat animasi)
    const k = new THREE.Group();
    const body = mesh(cached("koi", () => new THREE.CapsuleGeometry(0.045, 0.16, 4, 8)), pickOf(r, ["#f07a2a", "#f4f1ea", "#e6532d"]), { r: 0.4 });
    body.rotation.z = PI / 2; k.add(body);
    const tail = mesh(cached("koitail", () => new THREE.ConeGeometry(0.05, 0.1, 4)), "#f4a35a", {}, -0.15, 0, 0); tail.rotation.z = PI / 2; k.add(tail);
    k.position.y = 0.09;
    k.userData = { rad: 0.35 + r() * 0.35, speed: (0.35 + r() * 0.3) * (i % 2 ? 1 : -1), phase: r() * 6, cx: -0.2, cz: -0.25 };
    g.add(k); ctx.koi.push(k);
  }
  toro(g, 0.95, 0.12, 0.95, ctx, 0.85);
}
function waterfall(world, x, z, ctx) {
  const ch = new THREE.Group(); ch.position.set(x, 0, z); world.add(ch);
  for (const s of [-1, 1]) ch.add(mesh(roundedBox(U, 0.2, 0.18, 0.05), "#d9d0bf", {}, 0, -0.08, s * (U / 2 - 0.09)));
  ch.add(mesh(roundedBox(U, 0.05, U - 0.36, 0.02), "#73c2bd", { r: 0.12, op: 0.85, noShadow: true }, 0.02, -0.1, 0));
  const c = document.createElement("canvas"); c.width = 32; c.height = 128;
  const x2 = c.getContext("2d"); x2.fillStyle = "#8fd3cf"; x2.fillRect(0, 0, 32, 128);
  const r = rng(7);
  for (let i = 0; i < 40; i++) { x2.fillStyle = `rgba(255,255,255,${0.25 + r() * 0.5})`; x2.fillRect(r() * 32, r() * 128, 1 + r() * 2, 8 + r() * 22); }
  const tex = new THREE.CanvasTexture(c); tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(1, 2);
  const fallH = DEPTH + 0.6, geo = new THREE.PlaneGeometry(U - 0.4, fallH); geo.userData.own = true;
  const fall = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0.9, side: THREE.DoubleSide }));
  fall.rotation.y = PI / 2; fall.position.set(U / 2 + 0.05, -0.1 - fallH / 2, 0); ch.add(fall);
  for (let i = 0; i < 9; i++) {
    const f = mesh(SPH_LO, "#ffffff", { r: 1 }, U / 2 + 0.1 + r() * 0.15, -0.1 - fallH, (r() - 0.5) * (U - 0.4));
    f.scale.setScalar(0.06 + r() * 0.05); f.userData.phase = r() * 6; ch.add(f); ctx.foam.push(f);
  }
  ctx.fallTex = tex;
}
// Atap Jepang: lereng cekung dengan ujung sudut melengkung ke atas. ridge = panjang bubungan (0 = atap limas).
function jroof(w, d, h, ridge, lift) {
  return cached(`jroof${w}|${d}|${h}|${ridge}|${lift}`, () => {
    const W2 = w / 2, D2 = d / 2, R2 = ridge / 2, N = 10, M = 6, pos = [];
    const faces = [
      [[-W2, D2], [W2, D2], [-R2, 0], [R2, 0]],
      [[W2, -D2], [-W2, -D2], [R2, 0], [-R2, 0]],
      [[W2, D2], [W2, -D2], [R2, 0], [R2, 0]],
      [[-W2, -D2], [-W2, D2], [-R2, 0], [-R2, 0]],
    ];
    const P = ([a, b, c, e], u, v) => {
      const ex = a[0] + (b[0] - a[0]) * u, ez = a[1] + (b[1] - a[1]) * u;
      const tx = c[0] + (e[0] - c[0]) * u, tz = c[1] + (e[1] - c[1]) * u;
      const y = h * Math.pow(v, 1.5) + lift * Math.pow(Math.abs(2 * u - 1), 4) * Math.pow(1 - v, 2);
      return [ex + (tx - ex) * v, y, ez + (tz - ez) * v];
    };
    for (const f of faces) for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) {
      const a = P(f, i / N, j / M), b = P(f, (i + 1) / N, j / M), c = P(f, (i + 1) / N, (j + 1) / M), e = P(f, i / N, (j + 1) / M);
      pos.push(...a, ...b, ...c, ...a, ...c, ...e);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.computeVertexNormals();
    return g;
  });
}
function pagoda(g) { // pagoda lima tingkat: dinding putih, tiang merah, atap melengkung, lonceng emas, menara sorin
  const red = "#c8382c", roofC = "#434e63", tiers = [1.15, 1.0, 0.88, 0.76, 0.64];
  g.add(mesh(roundedBox(2.2, 0.16, 2.2, 0.03), "#a9a49a", {}, 0, 0.08, 0));
  g.add(mesh(roundedBox(1.75, 0.14, 1.75, 0.03), "#bdb8ad", {}, 0, 0.23, 0));
  for (let i = 0; i < 3; i++) g.add(mesh(roundedBox(0.55, 0.075, 0.14, 0.01), "#b3ada2", {}, 0, 0.04 + i * 0.075, 1.2 - i * 0.12));
  let y = 0.3;
  tiers.forEach((w, i) => {
    const h = i === 0 ? 0.5 : 0.3, b = w * 0.86;
    g.add(mesh(roundedBox(b, h, b, 0.01), "#f2ece0", {}, 0, y + h / 2, 0));
    for (const sgn of [-1, 1]) for (const t of [-1, 0, 1]) for (const [px, pz] of [[(sgn * b) / 2, (t * b) / 2], [(t * b) / 2, (sgn * b) / 2]]) {
      const p = mesh(CYL6, red, {}, px, y + h / 2, pz); p.scale.set(0.03, h, 0.03); g.add(p);
    }
    for (const [nx, nz] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) for (const o of [-0.25, 0.25]) { // panel jendela kisi
      const px = nx * (b / 2 + 0.008) + (nz !== 0 ? o * b : 0), pz = nz * (b / 2 + 0.008) + (nx !== 0 ? o * b : 0);
      const win = mesh(roundedBox(b * 0.3, h * 0.55, 0.015, 0.004), i === 0 && nz === 1 ? "#5b3a2a" : "#6b4630", {}, px, y + h * 0.5, pz);
      win.rotation.y = nx !== 0 ? PI / 2 : 0; g.add(win);
    }
    g.add(mesh(roundedBox(b + 0.06, 0.05, b + 0.06, 0.01), red, {}, 0, y + h, 0));
    y += h + 0.025;
    g.add(mesh(roundedBox(b + 0.16, 0.06, b + 0.16, 0.01), "#5a3a2c", {}, 0, y + 0.03, 0)); // konsol penyangga atap
    y += 0.06;
    const ov = w + 0.6;
    g.add(mesh(jroof(ov, ov, 0.34, 0, 0.13), roofC, { ds: true }, 0, y, 0));
    for (const [sx, sz] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      g.add(mesh(cached("bell", () => new THREE.ConeGeometry(0.035, 0.07, 6)), "#d9a93a", { r: 0.35 }, ((sx * ov) / 2) * 0.96, y + 0.07, ((sz * ov) / 2) * 0.96));
    }
    if (i < tiers.length - 1) { // pagar balkon tingkat berikutnya
      const nb = tiers[i + 1] * 0.86 + 0.2, ry = y + 0.27;
      for (const [nx, nz] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) {
        const rail = mesh(roundedBox(nb, 0.025, 0.025, 0.005), red, {}, (nx * nb) / 2, ry, (nz * nb) / 2); rail.rotation.y = nx !== 0 ? PI / 2 : 0; g.add(rail);
      }
    }
    y += i === tiers.length - 1 ? 0.34 : 0.17;
  });
  const sp = mesh(CYL, "#c9982f", { r: 0.35 }, 0, y + 0.45, 0); sp.scale.set(0.025, 0.9, 0.025); g.add(sp);
  for (let k = 0; k < 7; k++) { const rr = mesh(CYL, "#d9a93a", { r: 0.35 }, 0, y + 0.12 + k * 0.08, 0); rr.scale.set(0.06 - k * 0.004, 0.02, 0.06 - k * 0.004); g.add(rr); }
  const jewel = mesh(SPH_LO, "#e6b848", { r: 0.3 }, 0, y + 0.95, 0); jewel.scale.set(0.05, 0.07, 0.05); g.add(jewel);
}
function bentBox(w, h, d, bend) { // balok yang kedua ujungnya melengkung ke atas
  return cached(`bent${w}|${h}|${d}|${bend}`, () => {
    const g = new THREE.BoxGeometry(w, h, d, 16, 1, 1), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) { const x = p.getX(i) / (w / 2); p.setY(i, p.getY(i) + bend * x * x * x * x); }
    g.computeVertexNormals();
    return g;
  });
}
function toriiGate(parent, s = 1, x = 0, z = 0) {
  const t = new THREE.Group(); t.position.set(x, 0, z); t.scale.setScalar(s); parent.add(t);
  const red = "#d0392b", black = "#26252a";
  const pillar = cached("tpillar", () => new THREE.CylinderGeometry(0.062, 0.078, 1, 12));
  for (const sx of [-0.62, 0.62]) {
    const p = mesh(pillar, red, { r: 0.6 }, sx, 0.8, 0); p.scale.y = 1.56; p.rotation.z = sx > 0 ? 0.025 : -0.025; t.add(p);
    const foot = mesh(CYL, black, {}, sx, 0.08, 0); foot.scale.set(0.092, 0.16, 0.092); t.add(foot);
    t.add(mesh(roundedBox(0.28, 0.05, 0.28, 0.02), "#9c978d", {}, sx, 0.025, 0));
  }
  t.add(mesh(roundedBox(1.62, 0.09, 0.09, 0.02), red, {}, 0, 1.22, 0));
  t.add(mesh(roundedBox(0.09, 0.22, 0.07, 0.01), red, {}, 0, 1.35, 0));
  t.add(mesh(roundedBox(0.22, 0.26, 0.03, 0.01), black, {}, 0, 1.34, 0.05));
  t.add(mesh(roundedBox(0.15, 0.18, 0.01, 0.004), "#d9a93a", { r: 0.4 }, 0, 1.34, 0.067));
  t.add(mesh(bentBox(1.85, 0.08, 0.14, 0.05), red, {}, 0, 1.47, 0));
  t.add(mesh(bentBox(2.1, 0.11, 0.19, 0.12), black, {}, 0, 1.56, 0));
  return t;
}
function toriiPath(g, r, ctx) { // lorong beberapa torii di atas jalan batu
  for (let i = -2; i <= 2; i++) {
    const st = mesh(roundedBox(0.36, 0.05, 0.28, 0.02), pickOf(r, ["#8d9095", "#9a9ca0"]), {}, (r() - 0.5) * 0.08, 0.025, i * 0.42); st.rotation.y = r() * 0.4; g.add(st);
  }
  [[-0.75, 0.78], [0, 0.85], [0.75, 0.92]].forEach(([z, sc]) => toriiGate(g, sc, 0, z));
  toro(g, -0.98, 0, 0.95, ctx, 0.75);
  toro(g, 0.98, 0, 0.95, ctx, 0.75);
}
function plantStand(g, r) { // rak bertingkat berisi pot-pot kecil
  const wood = "#b98454";
  [0, 1, 2].forEach((i) => {
    const y = 0.3 + i * 0.32, z = 0.42 - i * 0.42;
    g.add(mesh(roundedBox(1.7, 0.07, 0.42, 0.02), shade(wood, "#ffffff", i * 0.05), {}, 0, y, z));
    for (const x of [-0.8, 0.8]) { const leg = mesh(CYL, shade(wood, "#000000", 0.15), {}, x, y / 2, z); leg.scale.set(0.035, y, 0.035); g.add(leg); }
    for (const x of [-0.55, 0, 0.55]) smallPot(g, x, y + 0.035, z, r, 0.3);
  });
}
function teaTable(g) {
  const rug = mesh(cached("rug", () => new THREE.CircleGeometry(0.95, 28)), "#e8d6b5", { ds: true, noShadow: true }, 0, 0.012, 0); rug.rotation.x = -PI / 2; g.add(rug);
  const top = mesh(CYL, "#c99766", {}, 0, 0.55, 0); top.scale.set(0.48, 0.05, 0.48); g.add(top);
  const leg = mesh(CYL, "#a87a4f", {}, 0, 0.27, 0); leg.scale.set(0.06, 0.52, 0.06); g.add(leg);
  const foot = mesh(CYL, "#a87a4f", {}, 0, 0.02, 0); foot.scale.set(0.24, 0.03, 0.24); g.add(foot);
  for (const [x, z] of [[-0.78, 0.15], [0.7, -0.35]]) {
    const seat = mesh(CYL, "#b98454", {}, x, 0.34, z); seat.scale.set(0.22, 0.05, 0.22); g.add(seat);
    const sl = mesh(CYL, "#a87a4f", {}, x, 0.16, z); sl.scale.set(0.04, 0.32, 0.04); g.add(sl);
  }
  const pot = mesh(SPH, "#eef2f3", { r: 0.3 }, 0, 0.68, 0); pot.scale.set(0.12, 0.1, 0.12); g.add(pot);
  const spout = mesh(CYL, "#eef2f3", {}, 0.14, 0.71, 0); spout.scale.set(0.02, 0.12, 0.02); spout.rotation.z = -0.9; g.add(spout);
  for (const [x, z] of [[-0.25, 0.2], [0.22, 0.22]]) { const cup = mesh(CYL, "#ffffff", { r: 0.3 }, x, 0.61, z); cup.scale.set(0.045, 0.07, 0.045); g.add(cup); }
}
function crates(g) { // peti panen berisi hasil kebun
  const crate = (x, y, z, ry, fill) => {
    const c = new THREE.Group(); c.position.set(x, y, z); c.rotation.y = ry; g.add(c);
    c.add(mesh(roundedBox(0.62, 0.4, 0.5, 0.03), "#c79a64", {}, 0, 0.2, 0));
    for (const yy of [0.12, 0.3]) c.add(mesh(roundedBox(0.64, 0.05, 0.52, 0.01), "#a97c4c", {}, 0, yy, 0));
    for (let i = 0; i < 8; i++) { const f = mesh(SPH, fill, { r: 0.35 }, -0.2 + (i % 4) * 0.13, 0.42, -0.1 + Math.floor(i / 4) * 0.2); f.scale.setScalar(0.07); c.add(f); }
  };
  crate(-0.35, 0, -0.25, 0.1, "#e8452f");
  crate(0.36, 0, -0.3, -0.15, "#8cc455");
  crate(0, 0.42, -0.28, 0.25, "#f0a020");
  const can = new THREE.Group(); can.position.set(0.5, 0, 0.5); g.add(can);
  const body = mesh(CYL, "#6d9a8a", { r: 0.5 }, 0, 0.15, 0); body.scale.set(0.15, 0.3, 0.15); can.add(body);
  const sp = mesh(CYL, "#6d9a8a", {}, 0.2, 0.25, 0); sp.scale.set(0.02, 0.3, 0.02); sp.rotation.z = -0.9; can.add(sp);
  can.add(mesh(cached("handle", () => new THREE.TorusGeometry(0.11, 0.018, 6, 12, PI)), "#5a8576", {}, 0, 0.3, 0));
  const sack = mesh(SPH, "#d9c49a", {}, -0.5, 0.24, 0.5); sack.scale.set(0.22, 0.26, 0.2); g.add(sack);
}
function toro(parent, x, y, z, ctx, s = 1) { // lentera batu kasuga bersegi enam
  const g = new THREE.Group(); g.position.set(x, y, z); g.scale.setScalar(s); parent.add(g);
  const st = "#b3ac9f", dk = "#9a9387";
  const hex = (rad, h, yy, col) => { const m = mesh(CYL6, col, { flat: true }, 0, yy, 0); m.scale.set(rad, h, rad); g.add(m); return m; };
  hex(0.2, 0.07, 0.035, dk); hex(0.15, 0.05, 0.095, st); hex(0.065, 0.36, 0.3, st); hex(0.085, 0.03, 0.3, dk); hex(0.19, 0.06, 0.51, dk);
  const box = mesh(CYL6, LAMP, { noShadow: true }, 0, 0.63, 0); box.scale.set(0.12, 0.18, 0.12); g.add(box);
  for (let k = 0; k < 6; k++) { const a = (k / 6) * PI * 2 + PI / 6; const p = mesh(CYL6, st, {}, Math.cos(a) * 0.13, 0.63, Math.sin(a) * 0.13); p.scale.set(0.022, 0.18, 0.022); g.add(p); }
  g.add(mesh(cached("toroRoof", () => new THREE.ConeGeometry(0.3, 0.16, 6)), st, { flat: true }, 0, 0.8, 0));
  for (let k = 0; k < 6; k++) { const a = (k / 6) * PI * 2; const c = mesh(SPH_LO, st, {}, Math.cos(a) * 0.29, 0.74, Math.sin(a) * 0.29); c.scale.setScalar(0.035); g.add(c); }
  hex(0.05, 0.04, 0.9, dk);
  const ball = mesh(SPH_LO, st, {}, 0, 0.95, 0); ball.scale.set(0.05, 0.06, 0.05); g.add(ball);
  const gl = glow(1.5); gl.position.y = 0.63; g.add(gl); ctx.glows.push(gl);
  const anchor = new THREE.Object3D(); anchor.position.y = 0.63; g.add(anchor); ctx.lamps.push(anchor);
  return g;
}
function yukimi(parent, x, y, z, ctx) { // lentera salju berkaki tiga, atap lebar
  const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g);
  const st = "#b3ac9f";
  for (let k = 0; k < 3; k++) {
    const a = (k / 3) * PI * 2, l = mesh(CYL6, st, {}, Math.cos(a) * 0.15, 0.14, Math.sin(a) * 0.15);
    l.scale.set(0.03, 0.28, 0.03); l.rotation.set(Math.sin(a) * 0.3, 0, -Math.cos(a) * 0.3); g.add(l);
  }
  const box = mesh(CYL6, LAMP, { noShadow: true }, 0, 0.36, 0); box.scale.set(0.1, 0.14, 0.1); g.add(box);
  g.add(mesh(cached("yukiRoof", () => new THREE.ConeGeometry(0.4, 0.12, 6)), st, { flat: true }, 0, 0.49, 0));
  const ball = mesh(SPH_LO, st, {}, 0, 0.58, 0); ball.scale.setScalar(0.05); g.add(ball);
  const gl = glow(1.0); gl.position.y = 0.36; g.add(gl); ctx.glows.push(gl);
}
function chochin(parent, x, y, z, ctx) { // lampion kertas merah
  const c = mesh(SPH, CHOCHIN, { noShadow: true }, x, y, z); c.scale.set(0.1, 0.14, 0.1); parent.add(c);
  for (const dy of [-0.13, 0.13]) { const cap = mesh(CYL, "#222226", {}, x, y + dy, z); cap.scale.set(0.06, 0.03, 0.06); parent.add(cap); }
  const gl = glow(0.9, "#ff9a6a"); gl.position.set(x, y, z); parent.add(gl); ctx.glows.push(gl);
}
function shoji(g, x, y, z, ry = 0) { // pintu geser kertas dengan kisi kayu; menyala hangat di malam hari
  const p = new THREE.Group(); p.position.set(x, y, z); p.rotation.y = ry; g.add(p);
  p.add(mesh(roundedBox(0.34, 0.6, 0.02, 0.004), SHOJI, { noShadow: true }));
  const wood = "#6b4c36";
  for (const yy of [-0.15, 0, 0.15]) p.add(mesh(roundedBox(0.32, 0.012, 0.03, 0.002), wood, { noShadow: true }, 0, yy, 0.006));
  for (const xx of [-0.06, 0.06]) p.add(mesh(roundedBox(0.012, 0.58, 0.03, 0.002), wood, { noShadow: true }, xx, 0, 0.006));
  for (const yy of [-0.29, 0.29]) p.add(mesh(roundedBox(0.34, 0.025, 0.035, 0.004), wood, { noShadow: true }, 0, yy, 0.006));
  for (const xx of [-0.16, 0.16]) p.add(mesh(roundedBox(0.025, 0.6, 0.035, 0.004), wood, { noShadow: true }, xx, 0, 0.006));
  return p;
}
function shrineHall(g, ctx) { // aula kuil: panggung kayu bertiang, dinding putih, tiang merah, atap besar, tali shimenawa
  const red = "#c8392b", wood = "#8b5a3c";
  g.add(mesh(roundedBox(2.25, 0.16, 2.0, 0.03), "#a9a49a", {}, 0, 0.08, 0));
  for (const x of [-0.8, -0.27, 0.27, 0.8]) for (const z of [-0.65, 0.65]) { const p = mesh(CYL, "#4a3426", {}, x, 0.31, z); p.scale.set(0.04, 0.3, 0.04); g.add(p); }
  g.add(mesh(roundedBox(1.9, 0.07, 1.6, 0.02), wood, {}, 0, 0.47, 0));
  for (let i = 0; i <= 6; i++) { const x = -0.9 + i * 0.3; if (Math.abs(x) < 0.31) continue; const p = mesh(CYL6, red, {}, x, 0.6, 0.77); p.scale.set(0.018, 0.2, 0.018); g.add(p); }
  for (const sx of [-1, 1]) g.add(mesh(roundedBox(0.62, 0.035, 0.035, 0.01), red, {}, sx * 0.61, 0.7, 0.77));
  for (let i = 0; i < 3; i++) g.add(mesh(roundedBox(0.5, 0.07, 0.14, 0.01), wood, {}, 0, 0.2 + i * 0.11, 1.05 - i * 0.1));
  g.add(mesh(roundedBox(1.4, 0.62, 1.05, 0.01), "#f3ede2", {}, 0, 0.82, -0.05));
  for (const sx of [-1, 1]) g.add(mesh(roundedBox(0.02, 0.4, 0.7, 0.005), "#3f6b54", {}, sx * 0.705, 0.82, -0.05));
  for (const x of [-0.45, 0.45]) g.add(mesh(roundedBox(0.3, 0.36, 0.02, 0.005), "#3f6b54", {}, x, 0.82, 0.48));
  g.add(mesh(roundedBox(0.36, 0.46, 0.02, 0.005), "#5b3a2a", {}, 0, 0.76, 0.48));
  for (const x of [-0.7, -0.24, 0.24, 0.7]) for (const z of [0.5, -0.6]) { const p = mesh(CYL6, red, {}, x, 0.84, z); p.scale.set(0.042, 0.7, 0.042); g.add(p); }
  g.add(mesh(roundedBox(1.55, 0.08, 1.2, 0.01), red, {}, 0, 1.17, -0.05));
  g.add(mesh(roundedBox(1.6, 0.05, 1.25, 0.01), "#f3ede2", {}, 0, 1.23, -0.05));
  g.add(mesh(jroof(2.4, 2.0, 0.8, 1.0, 0.2), "#4b5160", { ds: true }, 0, 1.25, -0.05));
  g.add(mesh(roundedBox(1.1, 0.09, 0.12, 0.02), "#2e3340", {}, 0, 2.07, -0.05));
  for (const sx of [-1, 1]) g.add(mesh(roundedBox(0.1, 0.16, 0.1, 0.02), "#d9a93a", { r: 0.35 }, sx * 0.56, 2.13, -0.05));
  const rope = mesh(cached("rope", () => new THREE.CapsuleGeometry(0.05, 0.9, 4, 10)), "#d8c08a", { r: 0.9 }, 0, 1.06, 0.6); rope.rotation.z = PI / 2; g.add(rope);
  for (const x of [-0.3, 0, 0.3]) { const p = mesh(roundedBox(0.06, 0.16, 0.01, 0.003), "#ffffff", {}, x, 0.93, 0.62); p.rotation.z = 0.15; g.add(p); }
  g.add(mesh(roundedBox(0.34, 0.16, 0.2, 0.02), "#7a4e33", {}, 0, 0.59, 0.6));
  for (const sx of [-1, 1]) { // patung penjaga komainu
    g.add(mesh(roundedBox(0.22, 0.16, 0.22, 0.02), "#9c978d", {}, sx * 0.85, 0.24, 0.9));
    const body = mesh(SPH_LO, "#b8b2a6", { flat: true }, sx * 0.85, 0.4, 0.88); body.scale.set(0.09, 0.11, 0.1); g.add(body);
    const head = mesh(SPH_LO, "#b8b2a6", { flat: true }, sx * 0.85, 0.53, 0.93); head.scale.setScalar(0.075); g.add(head);
  }
  chochin(g, -0.55, 1.0, 0.66, ctx); chochin(g, 0.55, 1.0, 0.66, ctx);
}
function teaHouse(g, r, ctx) { // rumah teh: beranda kayu, shoji yang menyala, atap genteng, tirai noren, lampion
  const dark = "#4a3426";
  g.add(mesh(roundedBox(2.15, 0.14, 1.8, 0.03), "#a7a299", {}, 0, 0.07, 0));
  g.add(mesh(roundedBox(2.0, 0.07, 1.65, 0.02), "#b07a4c", {}, 0, 0.2, 0));
  for (let i = 0; i < 7; i++) g.add(mesh(roundedBox(2.0, 0.006, 0.012, 0.002), "#8f5f39", { noShadow: true }, 0, 0.236, -0.7 + i * 0.23));
  g.add(mesh(roundedBox(1.5, 0.66, 1.05, 0.01), "#e9dfc9", {}, 0, 0.56, -0.15));
  for (let i = 0; i < 4; i++) shoji(g, -0.5625 + i * 0.375, 0.56, 0.385);
  for (let i = 0; i < 3; i++) shoji(g, 0.755, 0.56, -0.5 + i * 0.35, PI / 2);
  for (const x of [-0.75, 0, 0.75]) for (const z of [0.38, -0.68]) g.add(mesh(roundedBox(0.06, 0.7, 0.06, 0.01), dark, {}, x, 0.58, z));
  for (const x of [-0.95, 0.95]) g.add(mesh(roundedBox(0.06, 0.84, 0.06, 0.01), dark, {}, x, 0.65, 0.78));
  g.add(mesh(roundedBox(1.6, 0.06, 1.15, 0.01), dark, {}, 0, 0.92, -0.15));
  g.add(mesh(roundedBox(2.0, 0.05, 0.06, 0.01), dark, {}, 0, 1.05, 0.78));
  g.add(mesh(jroof(2.4, 2.05, 0.7, 0.9, 0.12), "#3f4654", { ds: true }, 0, 1.07, -0.02));
  g.add(mesh(roundedBox(1.0, 0.08, 0.1, 0.02), "#2b2f38", {}, 0, 1.79, -0.02));
  g.add(mesh(roundedBox(0.36, 0.2, 0.012, 0.003), "#2f4a6b", {}, 0, 0.78, 0.41));
  g.add(mesh(roundedBox(0.5, 0.1, 0.25, 0.03), "#9c978d", {}, 0, 0.05, 1.0));
  chochin(g, 0.95, 0.84, 0.86, ctx);
  smallPot(g, -0.75, 0.235, 0.6, r, 0.25, "#4d6a8f");
}
function zenGarden(g, r) { // taman batu: kerikil putih digaruk, lingkaran di sekitar batu berlumut, satu pohon momiji
  g.add(mesh(roundedBox(2.15, 0.08, 2.15, 0.03), "#8f8b83", {}, 0, 0.04, 0));
  g.add(mesh(roundedBox(1.95, 0.08, 1.95, 0.02), "#ece7db", {}, 0, 0.06, 0));
  const stones = [[-0.45, -0.3, 0.26], [0.45, 0.3, 0.22], [-0.25, 0.55, 0.15]];
  const lines = [];
  for (let i = 0; i < 15; i++) for (let j = 0; j < 19; j++) {
    const z = -0.86 + i * 0.123, x = -0.9 + j * 0.1;
    if (stones.every(([sx, sz, sr]) => Math.hypot(x - sx, z - sz) > sr + 0.36)) lines.push({ p: [x, 0.104, z], c: "#d3cdbf" });
  }
  g.add(instanced(cached("rake", () => new THREE.BoxGeometry(0.1, 0.012, 0.022)), WHITE, lines));
  for (const [sx, sz, sr] of stones) {
    for (const k of [0.12, 0.22, 0.32]) {
      const ring = mesh(cached(`zring${sr + k}`, () => new THREE.TorusGeometry(sr + k, 0.011, 3, 40)), "#d3cdbf", { noShadow: true }, sx, 0.104, sz);
      ring.rotation.x = -PI / 2; g.add(ring);
    }
    const m = blob(sr * 0.95, 1, r, "#6f9e45", 0.12); m.position.set(sx, 0.1, sz); m.scale.set(1, 0.25, 1); g.add(m);
    const st = blob(sr * 0.75, 0, r, pickOf(r, ["#8f8b83", "#a19c92", "#7d7a73"]), 0.25); st.position.set(sx, 0.18, sz); st.scale.set(1, 1.1, 0.85); st.rotation.y = r() * 3; g.add(st);
  }
  tree(g, 0.72, 0.1, -0.72, r, "momiji", 0.6);
}
function lanternSet(g, r, ctx) { // lentera batu besar, lentera salju, dan tiang lampion
  const moss = blob(0.6, 1, r, "#6f9e45", 0.12); moss.position.set(-0.3, 0.02, -0.2); moss.scale.set(1, 0.25, 1); g.add(moss);
  toro(g, -0.3, 0.08, -0.2, ctx, 1.7);
  yukimi(g, 0.5, 0, 0.35, ctx);
  rocks(g, 0.55, 0, -0.55, r, true);
  g.add(mesh(roundedBox(0.07, 1.1, 0.07, 0.01), "#4a3426", {}, -0.75, 0.55, 0.7));
  g.add(mesh(roundedBox(0.32, 0.05, 0.05, 0.01), "#4a3426", {}, -0.62, 1.07, 0.7));
  chochin(g, -0.5, 0.9, 0.7, ctx);
}
function matsuDecor(g, r) { // pinus bonsai di atas gundukan lumut, dikelilingi semak bulat yang dipangkas
  const base = mesh(CYL, "#e6e1d6", {}, 0, 0.02, 0); base.scale.set(1.05, 0.04, 1.05); g.add(base);
  const moss = blob(0.75, 1, r, "#6f9e45", 0.1); moss.position.set(-0.1, 0.02, -0.1); moss.scale.set(1, 0.22, 1); g.add(moss);
  tree(g, -0.15, 0.1, -0.15, r, "matsu", 1.55);
  rocks(g, 0.5, 0.02, 0.45, r, true);
  for (const [x, z, c, k] of [[0.55, -0.45, "#5f9e3e", 0.22], [-0.6, 0.55, "#e889a8", 0.2], [0.15, 0.7, "#6aa84a", 0.17]]) {
    const b = mesh(SPH, c, { r: 0.8 }, x, k * 0.75, z); b.scale.set(k, k * 0.8, k); g.add(b);
  }
}
function bambooJp(g, r) { // rumpun bambu, pagar bambu takegaki, dan bak air tsukubai
  bamboo(g, -0.4, 0, -0.35, r); bamboo(g, 0.25, 0, -0.6, r);
  for (let i = 0; i <= 20; i++) {
    const s = -0.98 + i * 0.098;
    for (const [x, z] of [[s, -0.98], [-0.98, s]]) { const p = mesh(CYL6, "#c2ad6c", {}, x, 0.3, z); p.scale.set(0.022, 0.6, 0.022); g.add(p); }
  }
  for (const y of [0.2, 0.45]) { g.add(mesh(roundedBox(1.98, 0.03, 0.05, 0.01), "#5b4a34", {}, 0, y, -0.95)); g.add(mesh(roundedBox(0.05, 0.03, 1.98, 0.01), "#5b4a34", {}, -0.95, y, 0)); }
  const basin = blob(0.22, 1, r, "#9d988e", 0.1); basin.position.set(0.45, 0.12, 0.45); basin.scale.set(1, 0.6, 1); g.add(basin);
  const water = mesh(CYL, "#6fbfc0", { r: 0.1, op: 0.85, noShadow: true }, 0.45, 0.24, 0.45); water.scale.set(0.13, 0.01, 0.13); g.add(water);
  const pipe = mesh(CYL, "#a3b85a", {}, 0.62, 0.36, 0.3); pipe.scale.set(0.025, 0.4, 0.025); pipe.rotation.set(0.5, 0, 1.0); g.add(pipe);
  rocks(g, 0.75, 0, 0.75, r, true);
}
function petalCarpet(g, r) { // kelopak sakura yang sudah jatuh di tanah
  for (let i = 0; i < 16; i++) {
    const p = mesh(cached("petalDot", () => new THREE.CircleGeometry(0.05, 6)), "#f6c3d1", { ds: true, noShadow: true }, (r() - 0.5) * 1.9, 0.015, (r() - 0.5) * 1.9);
    p.rotation.x = -PI / 2; g.add(p);
  }
}
function decor(g, kind, theme, r, ctx, bricks) {
  const scaled = (k) => { const sg = new THREE.Group(); sg.scale.setScalar(k); g.add(sg); return sg; };
  switch (kind) {
    case "kolam": if (theme === "jepang") koiPond(g, r, ctx); else pond(g, bricks, r); break;
    case "bangku": bench(g, 0, 0, 0); bush(g, -0.7, 0, 0.6, r); lantern(g, 0.7, 0, -0.6, ctx); break;
    case "bambu": if (theme === "jepang") bambooJp(g, r); else { bamboo(g, 0, 0, 0, r); rocks(g, 0.6, 0, 0.6, r); } break;
    case "pohon":
      if (theme === "teras") { const p = mesh(POT, "#d57d56", { r: 0.75 }); p.scale.setScalar(1.35); g.add(p); tree(g, 0, 0.85, 0, r, "hijau", 0.7); }
      else { tree(g, 0, 0, 0, r, pickOf(r, ["hijau", "hijau", "oranye"]), 1.3); rocks(g, 0.7, 0, 0.6, r); bush(g, -0.6, 0, 0.7, r); }
      break;
    case "rak": plantStand(g, r); break;
    case "meja": teaTable(scaled(1.2)); break;
    case "peti": crates(scaled(1.45)); break;
    case "kuil": pagoda(scaled(0.85)); break;
    case "sakura": tree(g, -0.1, 0, -0.1, r, "sakura", 1.45); petalCarpet(g, r); lantern(g, 0.8, 0, 0.75, ctx); break;
    case "torii": toriiPath(g, r, ctx); break;
    case "aula": shrineHall(g, ctx); break;
    case "rumah": teaHouse(g, r, ctx); break;
    case "zen": zenGarden(g, r); break;
    case "lentera": lanternSet(g, r, ctx); break;
    case "matsu": matsuDecor(g, r); break;
  }
}
function stringLights(world, from, to, topY, ctx) { // lampu tali melengkung di atas tembok teras
  const pts = [], n = Math.max(2, Math.round(from.distanceTo(to) / 1.6));
  for (let s = 0; s < n; s++) {
    const a = from.clone().lerp(to, s / n), b = from.clone().lerp(to, (s + 1) / n);
    const post = mesh(CYL, "#5d4330", {}, a.x, topY + 0.2, a.z); post.scale.set(0.025, 0.4, 0.025); world.add(post);
    for (let k = 0; k <= 8; k++) {
      const p = a.clone().lerp(b, k / 8); p.y = topY + 0.38 - 0.22 * Math.sin((PI * k) / 8); pts.push(p);
      if (k % 2 === 1) {
        const bulb = mesh(SPH_LO, LAMP, { noShadow: true }, p.x, p.y - 0.06, p.z); bulb.scale.setScalar(0.045); world.add(bulb);
        const gl = glow(0.45); gl.position.copy(bulb.position); world.add(gl); ctx.glows.push(gl);
        if (k === 3) ctx.lamps.push(bulb);
      }
    }
  }
  const geo = new THREE.BufferGeometry().setFromPoints(pts); geo.userData.own = true;
  world.add(new THREE.Line(geo, new THREE.LineBasicMaterial({ color: "#3a2f28" })));
}

// ---------- Pulau ----------
function buildWorld(tiles, lay) {
  const theme = THEMES[lay.theme] ? lay.theme : "taman", L = LOOK[theme], flat = theme === "teras";
  const world = new THREE.Group();
  const ctx = newCtx(theme);
  world.userData = ctx;
  const r = rng(99 + lay.cols * 131 + lay.rows * 17 + theme.charCodeAt(0));
  const { cols, rows } = lay, W = cols * 3 - 1, D = rows * 3 - 1, cx = (W - 1) / 2, cz = (D - 1) / 2;
  const pos = (bx, bz) => [(bx - cx) * U, (bz - cz) * U];
  ctx.dims = { W, D, cx, cz };
  const blocks = new Map(), key = (x, z) => `${x},${z}`;
  const put = (x, z, level, type) => blocks.set(key(x, z), { x, z, level, type });

  // Tiap petak 2x2 blok, antar petak dipisah jalan setapak 1 blok, dikelilingi satu cincin tepi.
  for (let x = -1; x <= W; x++) for (let z = -1; z <= D; z++) {
    const ring = x < 0 || z < 0 || x === W || z === D, gap = !ring && (x % 3 === 2 || z % 3 === 2);
    const level = !flat && ring && (x < 0 || z < 0) && r() < 0.45 ? 1 + (r() < 0.3 ? 1 : 0) : 0; // tepi belakang bertingkat
    put(x, z, level, ring ? "ring" : gap ? "path" : "slot");
  }
  if (!flat) {
    for (const [x, z] of [[-1, D], [W, -1]]) if (r() < 0.6) blocks.delete(key(x, z));
    for (let x = -1; x <= W; x++) if (r() < 0.55) put(x, -2, 1 + Math.floor(r() * 3), "ring");
    for (let z = -1; z <= D; z++) if (r() < 0.55) put(-2, z, 1 + Math.floor(r() * 3), "ring");
  }
  let fall = null; // kolam di tepi kanan → airnya mengalir jadi air terjun
  for (let rr = 0; rr < rows && fall === null; rr++) if (lay.cells[`${cols - 1},${rr}`] === "kolam") fall = rr * 3 + 1;
  if (fall !== null) {
    put(W, fall, 0, "channel");
    for (const z of [fall - 1, fall + 1]) if (r() < 0.8) put(W + 1, z, 0, "ring");
  }

  // Permukaan (instanced supaya ringan)
  const sideGeo = cached(`side${theme}`, () => {
    const g = new THREE.BoxGeometry(U, 1, U); g.translate(0, -0.5, 0);
    const p = g.attributes.position, col = [], top = new THREE.Color(L.side[0]), bot = new THREE.Color(L.side[1]), t = new THREE.Color();
    for (let i = 0; i < p.count; i++) { t.copy(bot).lerp(top, p.getY(i) + 1); col.push(t.r, t.g, t.b); }
    g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
    return g;
  });
  const caps = [], planks = [], sides = [], tufts = [], stones = [], flowers = [], bricks = [];
  for (const b of blocks.values()) {
    const [x, z] = pos(b.x, b.z), top = b.level * STEP, ch = b.type === "channel";
    const sideTop = ch ? -0.13 : flat ? top - 0.12 : top - 0.26;
    sides.push({ p: [x, sideTop, z], s: [1, sideTop + DEPTH, 1], c: pickOf(r, ["#ffffff", "#f2ece6", "#ece2d8"]) });
    if (ch) continue;
    const col = b.type === "path" ? L.path : L.cap;
    if (flat) for (let k = 0; k < 3; k++) planks.push({ p: [x, top - 0.06, z + ((k - 1) * U) / 3], c: pickOf(r, col) });
    else caps.push({ p: [x, top - 0.15, z], c: pickOf(r, col) });
    if (b.type === "ring") {
      for (let i = 0; i < L.tufts; i++) {
        tufts.push({ p: [x + (r() - 0.5) * U * 0.9, top, z + (r() - 0.5) * U * 0.9], rx: (r() - 0.5) * 0.5, ry: r() * 6, rz: (r() - 0.5) * 0.5,
          s: [1, 0.6 + r() * 0.8, 1], c: pickOf(r, ["#a3cf49", "#93c443", "#b6d955", "#8aba3f"]) });
      }
      if (L.flowers.length && r() < 0.3) for (let i = 0; i < 3; i++) flowers.push({ p: [x + (r() - 0.5) * 0.9, top + 0.06, z + (r() - 0.5) * 0.9], s: [0.05, 0.05, 0.05], c: pickOf(r, L.flowers) });
    }
    if (b.type === "path" && !flat && r() < 0.45) {
      stones.push({ p: [x + (r() - 0.5) * 0.2, top + 0.02, z + (r() - 0.5) * 0.2], ry: r() * 3, s: [0.42 + r() * 0.1, 1, 0.36 + r() * 0.1],
        c: theme === "jepang" ? pickOf(r, ["#8d9095", "#9a9ca0"]) : pickOf(r, ["#d8cdb8", "#cfc3ad", "#e0d6c3"]) });
    }
  }
  const white = WHITE;
  if (caps.length) world.add(instanced(roundedBox(U * 0.99, 0.3, U * 0.99, 0.09), white, caps));
  if (planks.length) world.add(instanced(roundedBox(U * 0.995, 0.12, U / 3 - 0.025, 0.03), white, planks));
  world.add(instanced(sideGeo, new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 1, vertexColors: true }), sides));
  if (tufts.length) world.add(instanced(TUFT, white, tufts));
  if (stones.length) world.add(instanced(roundedBox(1, 0.06, 1, 0.025), white, stones));
  if (flowers.length) world.add(instanced(SPH_LO, white, flowers));
  if (fall !== null) waterfall(world, ...pos(W, fall), ctx);

  // Isi petak: tanaman, hiasan, atau bedeng kosong
  const tileById = new Map(tiles.map((t) => [t.id, t])), tileGroups = [];
  for (let rr = 0; rr < rows; rr++) for (let cc = 0; cc < cols; cc++) {
    const k = `${cc},${rr}`, v = lay.cells[k], [x, z] = pos(cc * 3 + 0.5, rr * 3 + 0.5);
    const g = new THREE.Group(); g.position.set(x, 0, z); world.add(g); ctx.groups[k] = g;
    const rand = rng(cc * 97 + rr * 13 + 3);
    const hit = new THREE.Mesh(HIT_GEO, HIT_MAT); hit.position.y = 1.1; hit.userData.key = k; g.add(hit); ctx.hits.push(hit);
    const t = typeof v === "number" ? tileById.get(v) : null;
    if (t) {
      const top = recipe(t).pot ? potOn(g, rand, theme) : bed(g, bricks, rand, theme);
      const plant = buildPlant(t);
      plant.position.y = top;
      plant.userData = { phase: cc * 1.3 + rr * 1.7, baseY: top };
      g.add(plant);
      tileGroups.push({ tile: t, group: g, plant, key: k });
    } else if (typeof v === "string") decor(g, v, theme, rand, ctx, bricks);
    else bed(g, bricks, rand, theme);
  }
  if (bricks.length) world.add(instanced(roundedBox(0.32, 0.15, 0.2, 0.035), white, bricks));

  // Tepi pulau
  const edge = [...blocks.values()].filter((b) => b.type === "ring");
  const used = new Set();
  const at = (b) => { const [x, z] = pos(b.x, b.z); return [x, b.level * STEP, z]; };
  const take = (b) => used.add(key(b.x, b.z));
  if (flat) { // teras: tembok putih bertutup kayu di sisi belakang, lampu tali, pot-pot kecil
    const wallH = 0.85;
    const wall = (x, z, ry) => {
      const w = mesh(roundedBox(U, wallH, 0.22, 0.03), "#f1ece2", {}, x, wallH / 2, z); w.rotation.y = ry; world.add(w);
      const cap = mesh(roundedBox(U + 0.01, 0.07, 0.3, 0.02), "#b98454", {}, x, wallH + 0.035, z); cap.rotation.y = ry; world.add(cap);
    };
    for (const b of edge) {
      const [x, , z] = at(b);
      if (b.z === -1) wall(x, z - U / 2 + 0.11, 0);
      if (b.x === -1) wall(x - U / 2 + 0.11, z, PI / 2);
    }
    const [x0, z0] = pos(-1, -1), [x1] = pos(W, -1), [, z1] = pos(-1, D);
    const ex = x0 - U / 2 + 0.11, ez = z0 - U / 2 + 0.11;
    stringLights(world, new THREE.Vector3(ex, 0, ez), new THREE.Vector3(x1 + U / 2, 0, ez), wallH, ctx);
    stringLights(world, new THREE.Vector3(ex, 0, ez), new THREE.Vector3(ex, 0, z1 + U / 2), wallH, ctx);
    for (const b of edge) {
      const [x, y, z] = at(b), nearWall = b.x === -1 || b.z === -1;
      if (r() < (nearWall ? 0.5 : 0.12)) smallPot(world, x + (r() - 0.5) * 0.3, y, z + (r() - 0.5) * 0.3, r, 0.42 + r() * 0.2);
    }
  } else {
    const back = edge.filter((b) => b.x < 0 || b.z < 0).sort((a, b) => b.level - a.level);
    const bigTrees = theme === "jepang" ? ["sakura", "momiji", "matsu", "sakura"] : ["hijau", "oranye", "pinus", "hijau"];
    const chosen = [];
    for (const b of back) { // pohon di blok belakang yang tinggi, saling berjauhan
      if (chosen.length >= 4) break;
      if (chosen.every((c) => Math.abs(c.x - b.x) + Math.abs(c.z - b.z) >= 4)) chosen.push(b);
    }
    chosen.forEach((b, i) => { tree(world, ...at(b), r, bigTrees[i], 0.85 + r() * 0.35); take(b); });
    if (theme === "jepang") { // gerbang torii di tepi depan sebagai pintu masuk kebun
      const gx = Math.floor(W / 2), b = blocks.get(key(gx, D));
      if (b) { toriiGate(world, 1.15, pos(gx, D)[0] + U / 2, pos(gx, D)[1]); take(b); used.add(key(gx + 1, D)); }
    }
    const bb = back.find((b) => !used.has(key(b.x, b.z)));
    if (bb) { bamboo(world, ...at(bb), r); take(bb); }
    for (const [lx, lz] of [[-1, Math.floor(D / 2)], [Math.floor(W / 2), -1], [-1, D - 1], [W, Math.max(0, D - 2)]]) {
      const b = blocks.get(key(lx, lz));
      if (!b || b.type !== "ring" || used.has(key(lx, lz))) continue;
      lantern(world, ...at(b), ctx); take(b);
    }
    for (const b of edge) {
      if (used.has(key(b.x, b.z))) continue;
      const k = r();
      if (k < 0.16) bush(world, ...at(b), r);
      else if (k < 0.3) rocks(world, ...at(b), r, theme === "jepang");
    }
    for (let i = 0; i < 24; i++) { // kunang-kunang (hanya malam)
      const f = glow(0.32, "#fff1a8");
      f.userData = { base: new THREE.Vector3((r() - 0.5) * W * U, 0.6 + r() * 2.2, (r() - 0.5) * D * U), phase: r() * 10, speed: 0.4 + r() * 0.6 };
      world.add(f); ctx.flies.push(f);
    }
  }
  if (theme === "jepang") for (let i = 0; i < 28; i++) { // kelopak sakura berguguran
    const p = mesh(cached("petal", () => new THREE.PlaneGeometry(0.08, 0.06)), "#f7c0d0", { ds: true, noShadow: true });
    p.userData = { x: (r() - 0.5) * (W + 2) * U, z: (r() - 0.5) * (D + 2) * U, y: r() * 4, speed: 0.25 + r() * 0.25, phase: r() * 6 };
    world.add(p); ctx.petals.push(p);
  }
  return { world, tileGroups };
}
function disposeWorld(w) {
  w.traverse((o) => {
    if (o.isInstancedMesh) o.dispose();
    if (o.geometry && o.geometry.userData.own) o.geometry.dispose();
    if (o.isSprite) o.material.dispose();
  });
}

// ---------- Keadaan dan tampilan ----------
const TRAY_H = 136; // tinggi baki hiasan di bawah kebun saat mode atur
let world = null, tileGroups = [], tiles = [], lay = null, saved = null, last = "", lastSize = "";
let focus = null, inset = { left: 0, right: 0, top: 0, bottom: 0 }, host = { bar: true, labels: "auto", time: null };
function applyFocus() { // sorotan dari tombol Siram/Tumbuh/Panen/Penyakit di halaman
  for (const l of labels) l.el.classList.toggle("dim", !!focus && !focus.includes(l.tg.tile.status));
}
let selectedId = null, labels = [], sparkles = [], hovered = null, ring = null;
let editing = false, held = null, dropKey = null, grow = null;
const bar = document.getElementById("bar"), hint = document.getElementById("hint"), tip = document.getElementById("tip");
const tray = document.getElementById("tray"), floater = document.getElementById("float"), sizeTag = document.getElementById("sizetag");
const ringMat = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.85, depthWrite: false });

function newCtx(theme) {
  return { theme, lamps: [], glows: [], flies: [], koi: [], petals: [], foam: [], shishi: [], hits: [], groups: {}, fallTex: null, dims: null };
}
const isNight = () => lay.time === "malam" || (lay.time === "auto" && (new Date().getHours() < 6 || new Date().getHours() >= 18));
function applyTime() {
  const night = isNight(), ctx = world.userData;
  stage.classList.toggle("night", night);
  hemi.color.set(night ? 0x8a9cc8 : 0xfff3dc); hemi.groundColor.set(night ? 0x2a2630 : 0x5e5038); hemi.intensity = night ? 1.0 : 1.3;
  sun.color.set(night ? 0xa8bcff : 0xffe6c0); sun.intensity = night ? 1.3 : 2.8;
  fill.intensity = night ? 0.25 : 0.55;
  LAMP.emissiveIntensity = night ? 1.6 : 0.12;
  SHOJI.emissiveIntensity = night ? 0.85 : 0;
  CHOCHIN.emissiveIntensity = night ? 1.4 : 0.12;
  renderer.toneMappingExposure = night ? 1.15 : 1.0;
  ctx.glows.forEach((g) => (g.visible = night));
  ctx.flies.forEach((f) => (f.visible = night));
}
function placeLamps() {
  const ls = world.userData.lamps, n = ls.length;
  const idx = n ? [...new Set([0, Math.floor(n / 2), n - 1])] : [];
  lampLights.forEach((l, i) => {
    l.userData.on = i < idx.length;
    if (l.userData.on) ls[idx[i]].getWorldPosition(l.position);
  });
}

function render(args) {
  tiles = args.tiles || [];
  selectedId = args.selected ?? null;
  focus = args.focus || null;
  inset = { left: 0, right: 0, top: 0, bottom: 0, ...(args.inset || {}) };
  host = { bar: args.bar !== false, labels: args.labels || "auto", time: args.time || null };
  bar.style.display = host.bar || editing ? "" : "none";
  hint.style.display = host.bar || editing ? "" : "none";
  const incoming = args.layout || { theme: "taman", time: "auto", cols: 2, rows: 2, cells: {} };
  const key = JSON.stringify([tiles, incoming]);
  if (key === last) { applyFocus(); applyView(); return updateRing(); }
  last = key;
  if (editing) return; // jangan menimpa susunan yang sedang diatur
  lay = JSON.parse(JSON.stringify(incoming));
  if (host.time) lay.time = host.time; // halaman boleh memaksa siang/malam tanpa mengubah simpanan
  rebuild();
  drawBar();
}
function rebuild() {
  if (world) { scene.remove(world); disposeWorld(world); }
  labels.forEach((l) => l.el.remove());
  labels = []; sparkles = []; ring = null; hovered = null;
  ({ world, tileGroups } = buildWorld(tiles, lay));
  scene.add(world);
  world.updateMatrixWorld(true);
  for (const tg of tileGroups) makeLabel(tg);
  applyFocus();
  placeLamps();
  applyTime();
  updateRing();
  placeHandles();
  if (grow) { // petak baru muncul dari dalam tanah
    for (const [k, g] of Object.entries(world.userData.groups)) {
      const [c, r] = k.split(",").map(Number);
      if ((grow.axis === "x" ? c : r) >= grow.from) { g.userData.pop = -((grow.axis === "x" ? r : c) * 0.08); g.scale.setScalar(0.01); }
    }
    grow = null;
  }
  const size = `${lay.cols}x${lay.rows}|${lay.theme}`;
  if (size !== lastSize) { const first = !lastSize; lastSize = size; fit(first); }
}
function makeLabel(tg) {
  const t = tg.tile;
  if (t.status === "siap_panen") for (let k = 0; k < 4; k++) {
    const s = glow(0.28, "#fff4b0"); s.userData = { phase: k * 1.6 }; tg.group.add(s); sparkles.push(s);
  }
  const el = document.createElement("div");
  el.className = "label";
  const st = STATUS[t.status] || STATUS.sehat;
  el.innerHTML = (st.icon ? `<span class="badge" style="border-color:${st.color};color:${st.color}">${st.icon}</span>` : "")
    + `<span class="name"><span class="dot" style="background:${st.color}"></span><span></span><span class="st">${st.text}</span></span>`;
  el.querySelector(".name").children[1].textContent = t.nickname; // nama dari pengguna: jangan dirakit sebagai HTML
  el.classList.toggle("quiet", !st.icon);
  el.addEventListener("click", () => pick(t.id));
  el.addEventListener("mouseenter", showLabels);
  el.addEventListener("mouseleave", showLabels);
  stage.appendChild(el);
  const top = new THREE.Box3().setFromObject(tg.plant).max.y;
  labels.push({ el, tg, anchor: new THREE.Vector3(tg.group.position.x, Math.max(top, 1) + 0.3, tg.group.position.z) });
}
function updateRing() {
  if (ring) { ring.parent && ring.parent.remove(ring); ring = null; }
  const sel = tileGroups.find((x) => x.tile.id === selectedId);
  const k = editing ? dropKey : sel && sel.key;
  if (k && world.userData.groups[k]) {
    const bad = editing && held && held.from === "tray" && typeof lay.cells[k] === "number";
    ringMat.color.set(!editing ? "#ffffff" : bad ? "#ff7a6b" : "#a6ec7c");
    ring = new THREE.Mesh(RING_GEO, ringMat);
    ring.rotation.x = -PI / 2;
    ring.position.y = 0.03;
    world.userData.groups[k].add(ring);
  }
  showLabels();
}
function showLabels() { // nama muncul saat disorot atau dipilih; ikon status selalu tampil
  stage.classList.toggle("editing", editing);
  for (const l of labels) {
    l.el.style.display = host.labels === "none" ? "none" : "";
    const on = host.labels === "all" || l.tg.tile.id === selectedId || (hovered && l.tg.key === hovered) || l.el.matches(":hover");
    l.el.classList.toggle("selected", l.tg.tile.id === selectedId);
    l.el.classList.toggle("show", !!on);
  }
}
function pick(id) {
  selectedId = id;
  updateRing();
  emit({ type: "pilih", id });
}

// ---------- Bilah alat ----------
function chip(label, onClick, cls = "") {
  const b = document.createElement("button");
  b.className = `chip ${cls}`;
  b.textContent = label;
  b.addEventListener("click", onClick);
  return b;
}
const IDLE_HINT = "Seret kebun: putar · Seret di luar kebun: geser · Ctrl + gulir: zoom · Klik tanaman: detail";
const EDIT_HINT = "Seret hiasan dari baki ke petak · Seret isi petak untuk memindah · Tarik panah hijau untuk memperluas tanah";
function setEditing(on) {
  editing = on;
  held = null; dropKey = null;
  handles.visible = on;
  send("streamlit:setFrameHeight", { height: HEIGHT + (on ? TRAY_H : 0) });
  tray.classList.toggle("show", on);
  if (on) drawTray();
  updateRing(); drawBar();
}
function drawBar() {
  bar.replaceChildren();
  const row = () => { const d = document.createElement("div"); d.className = "row"; bar.appendChild(d); return d; };
  if (!editing) {
    const r1 = row();
    for (const [k, th] of Object.entries(THEMES)) r1.appendChild(chip(th.name, () => { if (lay.theme !== k) emit({ type: "atur", layout: { ...lay, theme: k } }); }, lay.theme === k ? "on" : ""));
    const r2 = row();
    r2.appendChild(chip(TIME_LABEL[lay.time], () => {
      lay.time = TIMES[(TIMES.indexOf(lay.time) + 1) % TIMES.length];
      applyTime(); drawBar();
      emit({ type: "atur", layout: lay });
    }));
    r2.appendChild(chip("✎ Atur kebun", () => { saved = JSON.stringify(lay); setEditing(true); }));
    hint.textContent = IDLE_HINT;
    return;
  }
  const r1 = row();
  r1.appendChild(chip("✓ Simpan", () => { setEditing(false); emit({ type: "atur", layout: lay }); }, "primary"));
  r1.appendChild(chip("Batal", () => { lay = JSON.parse(saved); setEditing(false); rebuild(); }));
  hint.textContent = EDIT_HINT;
}
let flashTimer = 0;
function flash(text) {
  hint.textContent = text;
  hint.classList.add("warn");
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => { hint.classList.remove("warn"); hint.textContent = editing ? EDIT_HINT : IDLE_HINT; }, 2400);
}

// ---------- Baki hiasan dengan pratinjau 3D ----------
// Pratinjau dirender sekali per hiasan dengan renderer kecil terpisah, lalu disimpan sebagai gambar.
const thumbR = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
thumbR.setPixelRatio(2);
thumbR.setSize(120, 92);
thumbR.toneMapping = THREE.ACESFilmicToneMapping;
const thumbScene = new THREE.Scene();
thumbScene.add(new THREE.HemisphereLight(0xfff3dc, 0x5e5038, 1.5));
const thumbSun = new THREE.DirectionalLight(0xffe6c0, 2.6); thumbSun.position.set(-6, 12, 8); thumbScene.add(thumbSun);
const thumbCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 100);
const thumbs = new Map();
function thumbnail(kind, theme) {
  const key = `${theme}|${kind}`;
  if (thumbs.has(key)) return thumbs.get(key);
  const g = new THREE.Group(), bricks = [], ctx = newCtx(theme);
  decor(g, kind, theme, rng(kind.charCodeAt(0) * 31 + kind.length), ctx, bricks);
  if (bricks.length) g.add(instanced(roundedBox(0.32, 0.15, 0.2, 0.035), WHITE, bricks));
  ctx.glows.forEach((s) => (s.visible = false));
  g.add(mesh(roundedBox(2.4, 0.24, 2.4, 0.08), LOOK[theme].cap[0], {}, 0, -0.12, 0));
  thumbScene.add(g);
  const box = new THREE.Box3().setFromObject(g), c = box.getCenter(new THREE.Vector3());
  thumbCam.position.copy(c).add(new THREE.Vector3(14, 12.5, 14));
  thumbCam.lookAt(c);
  thumbCam.updateMatrixWorld();
  const p = new THREE.Vector3();
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
    p.set(x, y, z).applyMatrix4(thumbCam.matrixWorldInverse);
    x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
  }
  const aspect = 120 / 92, h = Math.max(y1 - y0, (x1 - x0) / aspect) * 1.08;
  Object.assign(thumbCam, { left: (x0 + x1) / 2 - (h * aspect) / 2, right: (x0 + x1) / 2 + (h * aspect) / 2, top: (y0 + y1) / 2 + h / 2, bottom: (y0 + y1) / 2 - h / 2 });
  thumbCam.updateProjectionMatrix();
  thumbR.render(thumbScene, thumbCam);
  const url = thumbR.domElement.toDataURL();
  thumbScene.remove(g);
  disposeWorld(g);
  thumbs.set(key, url);
  return url;
}
function drawTray() {
  tray.replaceChildren();
  const list = document.createElement("div"); list.className = "cards"; tray.appendChild(list);
  const pending = [];
  for (const kind of THEMES[lay.theme].decor) {
    const card = document.createElement("div");
    card.className = "card"; card.dataset.kind = kind; card.title = `Seret ${DECOR_NAME[kind]} ke petak kebun`;
    const img = document.createElement("img"); img.alt = ""; img.draggable = false;
    const name = document.createElement("span"); name.textContent = DECOR_NAME[kind];
    card.append(img, name);
    card.addEventListener("pointerdown", (e) => startTrayDrag(e, kind, img));
    list.appendChild(card);
    pending.push([img, kind]);
  }
  const trash = document.createElement("div");
  trash.className = "card trash"; trash.id = "trash";
  trash.innerHTML = "<b>🗑</b><span>Buang</span>";
  trash.title = "Seret hiasan dari kebun ke sini untuk membuangnya";
  tray.appendChild(trash);
  const theme = lay.theme;
  (function next() { // satu pratinjau per bingkai, supaya layar tidak tersendat
    const item = pending.shift();
    if (!item || lay.theme !== theme) return;
    item[0].src = thumbnail(item[1], theme);
    requestAnimationFrame(next);
  })();
}

// ---------- Panah perluasan tanah ----------
const handles = new THREE.Group(); handles.visible = false; scene.add(handles);
const arrowGeo = (() => {
  const s = new THREE.Shape();
  s.moveTo(0, -0.2); s.lineTo(0.5, -0.2); s.lineTo(0.5, -0.46); s.lineTo(1.05, 0); s.lineTo(0.5, 0.46); s.lineTo(0.5, 0.2); s.lineTo(0, 0.2); s.closePath();
  const g = new THREE.ExtrudeGeometry(s, { depth: 0.14, bevelEnabled: true, bevelThickness: 0.04, bevelSize: 0.04, bevelSegments: 2 });
  g.rotateX(-PI / 2);
  return g;
})();
const arrowMat = new THREE.MeshStandardMaterial({ color: "#2fb862", emissive: "#2fb862", emissiveIntensity: 0.25, roughness: 0.5 });
const arrowHot = new THREE.MeshStandardMaterial({ color: "#57de86", emissive: "#57de86", emissiveIntensity: 0.55, roughness: 0.5 });
const ghostMat = new THREE.MeshStandardMaterial({ color: "#58c46a", emissive: "#2f9e4a", emissiveIntensity: 0.25, transparent: true, opacity: 0.4, depthWrite: false });
const ghostBed = new THREE.MeshStandardMaterial({ color: "#ffffff", emissive: "#d8ffd0", emissiveIntensity: 0.4, transparent: true, opacity: 0.75, depthWrite: false });
const cutMat = new THREE.MeshStandardMaterial({ color: "#ff6b5b", transparent: true, opacity: 0.35, depthWrite: false });
for (const axis of ["x", "z"]) {
  const h = new THREE.Group(); h.userData = { axis, offset: 0 }; h.rotation.y = axis === "x" ? 0 : -PI / 2; h.scale.setScalar(1.6);
  const a = new THREE.Mesh(arrowGeo, arrowMat); a.position.y = 0.32; a.castShadow = true; h.add(a);
  const pad = new THREE.Mesh(cached("hpad", () => new THREE.CircleGeometry(0.55, 24)), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.55, depthWrite: false }));
  pad.rotation.x = -PI / 2; pad.position.set(0.5, 0.3, 0); h.add(pad);
  const hit = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.8, 1.3), HIT_MAT); hit.position.set(0.5, 0.2, 0); hit.userData.handle = h; h.add(hit);
  h.userData.arrow = a;
  handles.add(h);
}
let ghost = null;
function edges() { // tepi kanan (x) dan depan (z) pulau dalam koordinat dunia saat ini
  const { W, D, cx, cz } = world.userData.dims;
  return { x: (W - cx) * U + U / 2, z: (D - cz) * U + U / 2, x0: (-1 - cx) * U - U / 2, z0: (-1 - cz) * U - U / 2, cx, cz };
}
function placeHandles() {
  const e = edges();
  for (const h of handles.children) {
    h.userData.base = h.userData.axis === "x" ? new THREE.Vector3(e.x + 0.3, 0, 0) : new THREE.Vector3(0, 0, e.z + 0.3);
    h.position.copy(h.userData.base);
  }
}
function minSide(axis) { // baris/kolom terakhir yang berisi tanaman tidak boleh terpotong
  let m = 1;
  for (const [k, v] of Object.entries(lay.cells)) if (typeof v === "number") { const [c, r] = k.split(",").map(Number); m = Math.max(m, (axis === "x" ? c : r) + 1); }
  return m;
}
function showGhost(axis, n, target) {
  if (ghost) { scene.remove(ghost); ghost = null; }
  if (target === n) return;
  const e = edges(), g = new THREE.Group(), cell = 3 * U;
  const lo = Math.min(n, target), hi = Math.max(n, target), len = (hi - lo) * cell;
  const across = axis === "x" ? e.z - e.z0 : e.x - e.x0, mid = axis === "x" ? (e.z + e.z0) / 2 : (e.x + e.x0) / 2;
  const start = (axis === "x" ? e.x : e.z) - (n - lo) * cell;
  if (target > n) {
    const slab = new THREE.Mesh(roundedBox(1, 1, 1, 0.01), ghostMat);
    slab.scale.set(len, DEPTH, across);
    slab.position.set(start + len / 2, -DEPTH / 2, 0);
    g.add(slab);
    const other = axis === "x" ? lay.rows : lay.cols;
    for (let i = n; i < target; i++) for (let j = 0; j < other; j++) {
      const a = ((i * 3 + 0.5) - (axis === "x" ? e.cx : e.cz)) * U, b = ((j * 3 + 0.5) - (axis === "x" ? e.cz : e.cx)) * U;
      const bedG = new THREE.Mesh(roundedBox(INNER + 0.25, 0.06, INNER + 0.25, 0.03), ghostBed);
      bedG.position.set(a, 0.05, axis === "x" ? b - mid : mid - b); bedG.renderOrder = 2; g.add(bedG);
    }
  } else {
    const cut = new THREE.Mesh(roundedBox(1, 1, 1, 0.01), cutMat);
    cut.scale.set(len, 0.9, across);
    cut.position.set(start + len / 2, 0.3, 0);
    g.add(cut);
  }
  if (axis === "z") { g.rotation.y = -PI / 2; g.position.x = mid; } else g.position.z = mid;
  ghost = g;
  scene.add(ghost);
  fit(false, ghost);
}
// Untuk sumbu z grup bayangan diputar -90°: x lokal menjadi z dunia, z lokal menjadi -x dunia.
function finishResize(axis, n, target) {
  if (ghost) { scene.remove(ghost); ghost = null; }
  sizeTag.classList.remove("show");
  if (target === n) { fit(); return placeHandles(); }
  for (const k of Object.keys(lay.cells)) { const [c, r] = k.split(",").map(Number); if ((axis === "x" ? c : r) >= target) delete lay.cells[k]; }
  if (axis === "x") lay.cols = target; else lay.rows = target;
  if (target > n) grow = { axis, from: n };
  rebuild();
}

// Bingkai kamera menyesuaikan ukuran kebun dan lebar layar; perubahan ukuran dianimasikan.
let view = { cx: 0, cy: 0, w: 10, h: 10 }, viewTo = view;
let pan = { x: 0, y: 0 }, upp = 0.02, panning = null; // geser kebun, dalam satuan dunia di bidang layar
function fit(snap = false, extra = null) {
  camera.lookAt(controls.target);
  camera.updateMatrixWorld();
  const box = new THREE.Box3();
  world.traverse((o) => { if (o.isMesh && o.material.opacity !== 0 && o.visible) box.expandByObject(o); });
  if (extra) box.expandByObject(extra);
  const p = new THREE.Vector3();
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
    p.set(x, y, z).applyMatrix4(camera.matrixWorldInverse);
    x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); y0 = Math.min(y0, p.y); y1 = Math.max(y1, p.y);
  }
  viewTo = { cx: (x0 + x1) / 2, cy: (y0 + y1) / 2, w: x1 - x0, h: y1 - y0 };
  if (snap) view = viewTo;
  resize();
}
function applyView() { // kebun dipusatkan di area yang tidak tertutup panel halaman (inset, dalam piksel)
  const W = stage.clientWidth || window.innerWidth, H = HEIGHT;
  const fw = Math.max(120, W - inset.left - inset.right), fh = Math.max(120, H - inset.top - inset.bottom);
  let h = view.h * 1.06 + (host.bar ? 1.6 : 0.6); // ruang ekstra di atas untuk bilah alat
  h = Math.max(h, (view.w * 1.06) / (fw / fh));
  upp = h / fh; // satuan dunia per piksel
  pan.x = THREE.MathUtils.clamp(pan.x, -view.w * 0.6, view.w * 0.6); pan.y = THREE.MathUtils.clamp(pan.y, -view.h * 0.6, view.h * 0.6);
  const cx = view.cx - ((inset.left - inset.right) / 2) * upp + pan.x, cy = view.cy + ((inset.top - inset.bottom) / 2) * upp + 0.3 + pan.y;
  camera.left = cx - (W / 2) * upp; camera.right = cx + (W / 2) * upp;
  camera.top = cy + (H / 2) * upp; camera.bottom = cy - (H / 2) * upp;
  camera.updateProjectionMatrix();
}
function resize() {
  if (FULL) HEIGHT = window.innerHeight;
  renderer.setSize(stage.clientWidth || window.innerWidth, HEIGHT);
  applyView();
}
window.addEventListener("resize", resize);

// Zoom: Ctrl + gulir atau tombol +/−. Gulir biasa tetap menggulir halaman.
function zoomBy(k) {
  camera.zoom = THREE.MathUtils.clamp(camera.zoom * k, controls.minZoom, controls.maxZoom);
  camera.updateProjectionMatrix();
}
renderer.domElement.addEventListener("wheel", (e) => {
  if (!e.ctrlKey && !e.metaKey && !FULL) return;
  e.preventDefault();
  zoomBy(e.deltaY < 0 ? 1.1 : 1 / 1.1);
}, { passive: false });
for (const [label, k] of [["+", 1.25], ["−", 0.8], ["⟲", 0]]) {
  const b = document.createElement("button");
  b.className = "zoom"; b.textContent = label;
  b.title = k ? (k > 1 ? "Perbesar" : "Perkecil") : "Kembalikan tampilan";
  b.addEventListener("click", () => {
    if (k) return zoomBy(k);
    camera.position.set(14, 12.5, 14); camera.zoom = 1; pan = { x: 0, y: 0 }; controls.target.set(0, 0, 0); controls.update(); fit(true);
  });
  document.getElementById("zoom").appendChild(b);
}

// ---------- Klik, sorot, seret ----------
const ray = new THREE.Raycaster(), mouse = new THREE.Vector2(), ground = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
let down = null;
function aim(e) {
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(mouse, camera);
  return e.clientX >= rect.left && e.clientX <= rect.right && e.clientY >= rect.top && e.clientY <= rect.bottom;
}
function hitKey(e) {
  if (!world || !aim(e)) return null;
  const h = ray.intersectObjects(world.userData.hits, false)[0];
  return h ? h.object.userData.key : null;
}
function groundPoint(e) { aim(e); return ray.ray.intersectPlane(ground, new THREE.Vector3()); }
const overTrash = (e) => { const t = document.getElementById("trash"); if (!t) return false; const r = t.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; };
function hideCell(key, on) { // sembunyikan isi petak selama pratinjau hiasan baru melayang di atasnya
  const g = key && world.userData.groups[key];
  if (g) g.children.forEach((ch) => { if (!ch.userData.key && ch !== ring) ch.visible = !on; });
}
function startTrayDrag(e, kind, img) {
  e.preventDefault();
  const g = new THREE.Group(), bricks = [], ctx = newCtx(lay.theme);
  decor(g, kind, lay.theme, rng(Date.now() & 0xffff), ctx, bricks);
  if (bricks.length) g.add(instanced(roundedBox(0.32, 0.15, 0.2, 0.035), WHITE, bricks));
  ctx.glows.forEach((s) => (s.visible = isNight()));
  g.visible = false; world.add(g);
  held = { from: "tray", kind, ghost: g, x: e.clientX, y: e.clientY };
  floater.style.backgroundImage = img.src ? `url(${img.src})` : "";
  moveFloater(e); floater.classList.add("show");
  controls.enabled = false;
}
function moveFloater(e) { floater.style.left = `${e.clientX}px`; floater.style.top = `${e.clientY}px`; }
function setDrop(k) {
  if (k === dropKey) return;
  if (held && held.from === "tray") { hideCell(dropKey, false); if (k && typeof lay.cells[k] !== "number") hideCell(k, true); }
  dropKey = k;
  updateRing();
}
// Fase capture: berjalan sebelum OrbitControls, supaya menyeret isi petak atau panah tidak ikut memutar kamera.
stage.addEventListener("pointerdown", (e) => {
  if (e.target !== renderer.domElement) return;
  down = [e.clientX, e.clientY];
  if (!editing) return;
  aim(e);
  const hh = ray.intersectObjects(handles.children.map((h) => h.children[2]), false)[0];
  if (hh) {
    const h = hh.object.userData.handle, axis = h.userData.axis, n = axis === "x" ? lay.cols : lay.rows;
    held = { from: "handle", h, axis, n, target: n, p0: groundPoint(e) };
    controls.enabled = false;
    return;
  }
  const k = hitKey(e);
  if (k && lay.cells[k] !== undefined) { held = { from: "cell", key: k }; dropKey = k; controls.enabled = false; updateRing(); }
}, true);
stage.addEventListener("pointerdown", (e) => { // fase capture juga; berjalan setelah penanganan mode Atur di atas
  if (e.target !== renderer.domElement || held) return;
  const outside = !(world && aim(e) && ray.intersectObject(world, true).length);
  if (e.button === 2 || e.button === 1 || (e.button === 0 && (outside || e.shiftKey))) {
    panning = { x: e.clientX, y: e.clientY };
    controls.enabled = false;
    renderer.domElement.style.cursor = "grabbing";
  }
}, true);
renderer.domElement.addEventListener("contextmenu", (e) => e.preventDefault());
window.addEventListener("pointermove", (e) => {
  if (panning) {
    const k = upp / camera.zoom;
    pan.x -= (e.clientX - panning.x) * k; pan.y += (e.clientY - panning.y) * k;
    panning = { x: e.clientX, y: e.clientY };
    return applyView();
  }
  if (held && held.from === "handle") {
    const p = groundPoint(e);
    if (!p || !held.p0) return;
    const ax = held.axis, cell = 3 * U, d = ax === "x" ? p.x - held.p0.x : p.z - held.p0.z;
    const lo = minSide(ax), want = held.n + Math.round(d / cell);
    const target = THREE.MathUtils.clamp(want, lo, MAX_SIDE);
    held.h.userData.offset = THREE.MathUtils.clamp(d, (lo - held.n) * cell - 0.4, (MAX_SIDE - held.n) * cell + 0.4);
    if (target !== held.target) { held.target = target; showGhost(ax, held.n, target); }
    const cols = ax === "x" ? target : lay.cols, rows = ax === "z" ? target : lay.rows, diff = target - held.n;
    sizeTag.textContent = want > MAX_SIDE ? `Paling besar ${MAX_SIDE}×${MAX_SIDE}` : want < lo ? "Masih ada tanaman di sini"
      : `${cols} × ${rows} petak${diff ? ` (${diff > 0 ? "+" : "−"}${Math.abs(diff)} ${ax === "x" ? "kolom" : "baris"})` : ""}`;
    sizeTag.classList.toggle("warn", want > MAX_SIDE || want < lo);
    sizeTag.classList.add("show");
    const left = e.clientX + 16 + sizeTag.offsetWidth > window.innerWidth - 8 ? e.clientX - 16 - sizeTag.offsetWidth : e.clientX + 16;
    sizeTag.style.left = `${left}px`; sizeTag.style.top = `${e.clientY - 34}px`;
    return;
  }
  if (held && held.from === "tray") {
    moveFloater(e);
    const k = hitKey(e);
    setDrop(k);
    const g = held.ghost, ok = k && typeof lay.cells[k] !== "number";
    g.visible = !!ok;
    floater.classList.toggle("hide", !!ok);
    if (ok) g.position.copy(world.userData.groups[k].position);
    return;
  }
  if (held && held.from === "cell") {
    const k = hitKey(e);
    if (k) setDrop(k);
    document.getElementById("trash")?.classList.toggle("hot", overTrash(e));
    return;
  }
  if (e.target !== renderer.domElement) return;
  for (const h of handles.children) h.userData.arrow.material = arrowMat;
  if (editing && aim(e)) {
    const hh = ray.intersectObjects(handles.children.map((h) => h.children[2]), false)[0];
    if (hh) { hh.object.userData.handle.userData.arrow.material = arrowHot; renderer.domElement.style.cursor = "ew-resize"; tip.classList.remove("show"); return; }
  }
  const k = hitKey(e);
  if (k !== hovered) { hovered = k; showLabels(); }
  const v = k ? lay.cells[k] : null;
  tip.textContent = !k || editing || typeof v === "number" ? "" : v ? DECOR_NAME[v] || "" : "Bedeng kosong · klik untuk menanam";
  tip.style.left = `${e.offsetX + 14}px`; tip.style.top = `${e.offsetY + 14}px`;
  tip.classList.toggle("show", !!tip.textContent);
  renderer.domElement.style.cursor = k && (editing ? lay.cells[k] !== undefined : typeof v !== "string") ? (editing ? "grab" : "pointer") : k ? "" : "move";
});
renderer.domElement.addEventListener("pointerleave", () => { hovered = null; tip.classList.remove("show"); showLabels(); });
window.addEventListener("pointerup", (e) => {
  if (panning) {
    const moved = down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5;
    panning = null; controls.enabled = true; renderer.domElement.style.cursor = "";
    if (moved) { down = null; return; }
  }
  const h = held;
  if (h) {
    held = null; controls.enabled = true; down = null;
    if (h.from === "handle") { h.h.userData.offset = 0; return finishResize(h.axis, h.n, h.target); }
    if (h.from === "tray") {
      floater.classList.remove("show", "hide");
      world.remove(h.ghost); disposeWorld(h.ghost);
      hideCell(dropKey, false);
      let k = dropKey;
      const tapped = Math.hypot(e.clientX - h.x, e.clientY - h.y) < 6;
      if (tapped) { // ketuk kartu = taruh di bedeng kosong pertama
        k = null;
        for (let r = 0; r < lay.rows && !k; r++) for (let c = 0; c < lay.cols && !k; c++) if (lay.cells[`${c},${r}`] === undefined) k = `${c},${r}`;
        if (!k) { dropKey = null; updateRing(); return flash("Tidak ada bedeng kosong. Tarik panah hijau untuk memperluas tanah."); }
      }
      dropKey = null;
      if (!k) return updateRing();
      if (typeof lay.cells[k] === "number") { updateRing(); return flash("Petak ini berisi tanaman; pilih petak lain"); }
      lay.cells[k] = h.kind;
      rebuild();
      const g = world.userData.groups[k]; if (g) { g.userData.pop = 0; g.scale.setScalar(0.01); }
      return;
    }
    if (h.from === "cell") {
      const from = h.key, to = dropKey;
      dropKey = null;
      const t = document.getElementById("trash");
      if (t && overTrash(e)) {
        t.classList.remove("hot");
        if (typeof lay.cells[from] === "number") { updateRing(); return flash("Tanaman tidak bisa dibuang di sini. Hapus lewat menu tanaman di bawah."); }
        delete lay.cells[from];
        return rebuild();
      }
      if (to && to !== from) { // tukar isi dua petak
        const a = lay.cells[from], b = lay.cells[to];
        lay.cells[to] = a;
        if (b === undefined) delete lay.cells[from]; else lay.cells[from] = b;
        rebuild();
        const g = world.userData.groups[to]; if (g) g.userData.pop = 0.55;
      } else updateRing();
      return;
    }
  }
  if (!down || e.target !== renderer.domElement || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return; // seret = putar, bukan klik
  down = null;
  if (editing) return;
  const k = hitKey(e);
  if (!k) return;
  const v = lay.cells[k];
  if (typeof v === "number") pick(v);
  else if (v === undefined) emit({ type: "kosong" });
});

// ---------- Animasi ----------
const clock = new THREE.Clock(), v3 = new THREE.Vector3();
const easeBack = (x) => 1 + 2.70158 * Math.pow(x - 1, 3) + 1.70158 * Math.pow(x - 1, 2);
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.05), t = clock.elapsedTime;
  controls.update();
  if (!world) return;
  if (Math.abs(view.w - viewTo.w) + Math.abs(view.h - viewTo.h) + Math.abs(view.cx - viewTo.cx) + Math.abs(view.cy - viewTo.cy) > 0.001) {
    const k = 1 - Math.exp(-dt * 7);
    view = { cx: view.cx + (viewTo.cx - view.cx) * k, cy: view.cy + (viewTo.cy - view.cy) * k, w: view.w + (viewTo.w - view.w) * k, h: view.h + (viewTo.h - view.h) * k };
    applyView();
  }
  const night = isNight(), u = world.userData;
  for (const tg of tileGroups) {
    const p = tg.plant;
    p.rotation.x = Math.sin(t * 1.3 + p.userData.phase) * 0.025;
    const lift = !editing && (tg.key === hovered || tg.tile.id === selectedId) ? 0.1 : 0;
    p.position.y += (p.userData.baseY + lift - p.position.y) * 0.15;
  }
  for (const [k, g] of Object.entries(u.groups)) {
    if (g.userData.pop !== undefined) { // muncul dari tanah dengan sedikit memantul
      g.userData.pop += dt * 2.2;
      const x = THREE.MathUtils.clamp(g.userData.pop, 0, 1), s = Math.max(0.01, easeBack(x));
      g.scale.setScalar(s); g.position.y = (1 - x) * -0.5;
      if (x >= 1) { delete g.userData.pop; g.scale.setScalar(1); g.position.y = 0; }
      continue;
    }
    const lift = held && held.from === "cell" && held.key === k ? 0.45 + Math.sin(t * 6) * 0.05 : 0;
    g.position.y += (lift - g.position.y) * 0.2;
  }
  if (held && held.from === "tray" && held.ghost.visible) { held.ghost.position.y = 0.3 + Math.sin(t * 5) * 0.06; held.ghost.rotation.y = Math.sin(t * 2) * 0.08; }
  for (const h of handles.children) { // panah bergoyang mengajak ditarik; saat ditarik mengikuti kursor
    const dragging = held && held.from === "handle" && held.h === h;
    const off = dragging ? h.userData.offset : Math.max(0, Math.sin(t * 3)) * 0.18;
    h.position.copy(h.userData.base || h.position);
    if (h.userData.axis === "x") h.position.x += off; else h.position.z += off;
  }
  if (ghost) { const a = 0.22 + Math.sin(t * 5) * 0.1; ghostMat.opacity = a; cutMat.opacity = a + 0.08; ghostBed.opacity = 0.45 + Math.sin(t * 5) * 0.15; }
  sparkles.forEach((s, i) => {
    const k = t * 1.2 + s.userData.phase;
    s.position.set(Math.cos(k) * 0.75, 1.5 + Math.sin(k * 1.7) * 0.3, Math.sin(k) * 0.75);
    s.material.opacity = 0.6 + Math.sin(t * 4 + i) * 0.4;
  });
  if (u.fallTex) u.fallTex.offset.y = (u.fallTex.offset.y + 0.02) % 1;
  for (const f of u.foam) f.position.y = -0.1 - (DEPTH + 0.6) + Math.abs(Math.sin(t * 3 + f.userData.phase)) * 0.12;
  for (const k of u.koi) {
    const d = k.userData, a = t * d.speed + d.phase;
    k.position.x = d.cx + Math.cos(a) * d.rad; k.position.z = d.cz + Math.sin(a) * d.rad;
    k.rotation.y = d.speed > 0 ? -a - PI / 2 : -a + PI / 2;
  }
  for (const p of u.shishi) { // pancuran bambu: perlahan terisi, lalu mengetuk batu
    const c = (t * 0.22 + p.userData.phase) % 1;
    p.rotation.z = c < 0.88 ? 0.32 - 0.5 * (c / 0.88) : -0.18 + 0.5 * ((c - 0.88) / 0.12);
  }
  for (const p of u.petals) {
    const d = p.userData;
    d.y -= dt * d.speed;
    if (d.y < 0) d.y = 3.5;
    p.position.set(d.x + Math.sin(t + d.phase) * 0.4, d.y, d.z + Math.cos(t * 0.7 + d.phase) * 0.3);
    p.rotation.set(t * 2 + d.phase, t + d.phase, 0);
  }
  if (night) for (const f of u.flies) {
    const d = f.userData, k = t * d.speed + d.phase;
    f.position.set(d.base.x + Math.sin(k) * 0.6, d.base.y + Math.sin(k * 1.3) * 0.3, d.base.z + Math.cos(k * 0.8) * 0.6);
    f.material.opacity = 0.35 + Math.max(0, Math.sin(k * 2.3)) * 0.65;
  }
  lampLights.forEach((l, i) => { l.intensity = night && l.userData.on ? 3.2 + Math.sin(t * 6 + i * 2) * 0.25 + Math.sin(t * 13 + i) * 0.15 : 0; });
  if (ring) ring.material.opacity = 0.55 + Math.sin(t * 3) * 0.3;
  renderer.render(scene, camera);
  const width = renderer.domElement.clientWidth;
  for (const l of labels) {
    v3.copy(l.anchor).project(camera);
    l.el.style.left = `${(v3.x * 0.5 + 0.5) * width}px`;
    l.el.style.top = `${(-v3.y * 0.5 + 0.5) * HEIGHT}px`;
  }
});
