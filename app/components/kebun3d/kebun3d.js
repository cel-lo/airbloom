// Kebun 3D bergaya diorama cozy game untuk halaman Kebunku.
// Streamlit mengirim tanaman (tiles) dan tata letak (layout); kebun mengirim balik klik dan perubahan tata letak.
// Semua bentuk dibuat dari kode (low-poly), tanpa model atau gambar dari luar.
import * as THREE from "three";
import { OrbitControls } from "./three/OrbitControls.js";

const HEIGHT = 560;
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
  jepang: { name: "⛩ Jepang", decor: ["kuil", "kolam", "sakura", "torii"] },
};
const DECOR_NAME = { kolam: "Kolam", bangku: "Bangku", bambu: "Bambu", pohon: "Pohon", rak: "Rak pot", meja: "Meja teh",
  peti: "Peti panen", kuil: "Pagoda", sakura: "Sakura", torii: "Gerbang torii" };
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
send("streamlit:setFrameHeight", { height: HEIGHT });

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
function mesh(geo, hex, o = {}, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geo, hex === LAMP ? LAMP : mat(hex, o));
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
  const trunk = mesh(cached("trunk", () => new THREE.CylinderGeometry(0.07, 0.13, 1, 6)), kind === "sakura" ? "#6e4536" : "#7a5236", { flat: true }, 0, 0.5, 0);
  g.add(trunk);
  if (kind === "pinus") {
    for (let k = 0; k < 4; k++) {
      const c = mesh(cached(`pine${k}`, () => new THREE.ConeGeometry(0.55 - k * 0.11, 0.6, 7)), pickOf(r, ["#3f7a45", "#4a8a4e"]), { flat: true }, 0, 0.75 + k * 0.33, 0);
      c.rotation.y = r(); g.add(c);
    }
    return g;
  }
  if (kind === "matsu") { // pinus Jepang: dahan miring dengan bantalan daun pipih
    trunk.rotation.z = 0.25;
    for (const [px, py, pz, k] of [[0.25, 1.05, 0, 0.42], [-0.3, 0.8, 0.2, 0.34], [0.1, 0.7, -0.35, 0.3], [0.4, 1.35, 0.1, 0.3]]) {
      const b = blob(k, 1, r, pickOf(r, ["#3e6f3a", "#47803f"]), 0.1); b.position.set(px, py, pz); b.scale.y = 0.45; g.add(b);
    }
    return g;
  }
  const cols = { hijau: ["#5f9e3e", "#6fae48", "#4f8c35"], oranye: ["#e89a3c", "#f0b24a", "#d9852e"], sakura: ["#f4b6c8", "#f7c6d4", "#ec9fb8"] }[kind];
  const n = kind === "sakura" ? 6 : 3;
  for (let k = 0; k < n; k++) {
    const a = (k / n) * PI * 2 + r(), d = k === 0 ? 0 : 0.28 + r() * 0.15;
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
function koiPond(g, r, ctx) { // kolam koi bertepi batu dengan jembatan merah melengkung
  g.add(mesh(roundedBox(INNER + 0.1, 0.05, INNER + 0.1, 0.03), "#2f5d63", {}, 0, 0.03, 0));
  g.add(mesh(roundedBox(INNER + 0.2, 0.04, INNER + 0.2, 0.02), "#6fbfc0", { r: 0.1, op: 0.8, noShadow: true }, 0, 0.12, 0));
  for (let i = 0; i < 22; i++) {
    const t = i / 22, side = Math.floor(t * 4), f = ((t * 4) % 1) - 0.5, e = INNER / 2 + 0.12;
    const [x, z] = [[f * 2 * e, -e], [e, f * 2 * e], [-f * 2 * e, e], [-e, -f * 2 * e]][side];
    const s = blob(0.17 + r() * 0.08, 0, r, pickOf(r, ["#a9a59c", "#bab5aa", "#9b978f"]), 0.25); s.position.set(x, 0.1, z); s.scale.y = 0.7; g.add(s);
  }
  for (let i = 0; i < 3; i++) {
    const pad = mesh(cached("pad", () => new THREE.CircleGeometry(0.19, 14, 0.4, PI * 2 - 0.5)), "#6fb04a", { ds: true }, -0.5 + r() * 0.3, 0.15, (i - 1) * 0.5);
    pad.rotation.set(-PI / 2, 0, r() * 6); g.add(pad);
  }
  const red = "#c8402f";
  for (let i = -5; i <= 5; i++) {
    const t = i / 5, y = 0.2 + 0.32 * Math.cos((t * PI) / 2);
    const p = mesh(roundedBox(0.18, 0.05, 0.6, 0.015), "#a46f45", {}, t * 1.05, y, 0.35); p.rotation.z = -Math.sin((t * PI) / 2) * 0.45; g.add(p);
    if (i % 2 === 0) for (const zz of [0.07, 0.63]) { const post = mesh(CYL, red, {}, t * 1.05, y + 0.14, zz); post.scale.set(0.025, 0.28, 0.025); g.add(post); }
  }
  for (const zz of [0.07, 0.63]) for (let i = -5; i < 5; i++) {
    const a = i / 5, b = (i + 1) / 5, ya = 0.48 + 0.32 * Math.cos((a * PI) / 2), yb = 0.48 + 0.32 * Math.cos((b * PI) / 2);
    const rail = mesh(CYL, red, {}, ((a + b) / 2) * 1.05, (ya + yb) / 2, zz); rail.scale.set(0.02, Math.hypot(1.05 / 5, yb - ya), 0.02);
    rail.rotation.z = PI / 2 + Math.atan2(yb - ya, 1.05 / 5); g.add(rail);
  }
  for (let i = 0; i < 4; i++) { // ikan koi berenang melingkar (lihat animasi)
    const k = new THREE.Group();
    const body = mesh(cached("koi", () => new THREE.CapsuleGeometry(0.045, 0.16, 4, 8)), pickOf(r, ["#f07a2a", "#f4f1ea", "#e6532d"]), { r: 0.4 });
    body.rotation.z = PI / 2; k.add(body);
    const tail = mesh(cached("koitail", () => new THREE.ConeGeometry(0.05, 0.1, 4)), "#f4a35a", {}, -0.15, 0, 0); tail.rotation.z = PI / 2; k.add(tail);
    k.position.y = 0.09;
    k.userData = { rad: 0.35 + r() * 0.35, speed: (0.35 + r() * 0.3) * (i % 2 ? 1 : -1), phase: r() * 6, cx: -0.2, cz: -0.25 };
    g.add(k); ctx.koi.push(k);
  }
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
function pagoda(g) {
  g.add(mesh(roundedBox(2.0, 0.2, 2.0, 0.04), "#b9b3a8", {}, 0, 0.1, 0));
  g.add(mesh(roundedBox(0.6, 0.1, 0.3, 0.02), "#a8a296", {}, 0, 0.05, 1.12));
  let y = 0.2;
  [1.25, 1.0, 0.78].forEach((w, i) => {
    const h = i === 0 ? 0.55 : 0.36;
    g.add(mesh(roundedBox(w, h, w, 0.02), "#f3ede2", {}, 0, y + h / 2, 0));
    for (const [px, pz] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const p = mesh(CYL6, "#c8382c", {}, (px * w) / 2, y + h / 2, (pz * w) / 2); p.scale.set(0.05, h, 0.05); g.add(p); }
    g.add(mesh(roundedBox(w + 0.08, 0.06, w + 0.08, 0.02), "#b8322a", {}, 0, y + h, 0));
    if (i === 0) g.add(mesh(roundedBox(0.32, 0.36, 0.03, 0.01), "#5b3a2a", {}, 0, y + 0.2, w / 2 + 0.01));
    y += h + 0.03;
    g.add(mesh(roundedBox(w + 0.75, 0.05, w + 0.75, 0.02), "#36404f", {}, 0, y, 0));
    const roof = mesh(cached(`roof${w}`, () => new THREE.ConeGeometry((w / 2 + 0.3) * Math.SQRT2, 0.38, 4)), "#465266", { flat: true }, 0, y + 0.19, 0);
    roof.rotation.y = PI / 4; g.add(roof);
    y += 0.24;
  });
  const spire = mesh(CYL, "#d9a93a", { r: 0.4 }, 0, y + 0.25, 0); spire.scale.set(0.03, 0.5, 0.03); g.add(spire);
  for (let k = 0; k < 3; k++) { const ring = mesh(CYL, "#d9a93a", { r: 0.4 }, 0, y + 0.12 + k * 0.1, 0); ring.scale.set(0.07, 0.025, 0.07); g.add(ring); }
}
function torii(g, r) {
  const t = new THREE.Group(); t.scale.setScalar(1.15); g.add(t);
  const red = "#d23b2c", black = "#2b2a2e";
  for (const s of [-0.62, 0.62]) {
    const p = mesh(CYL, red, {}, s, 0.75, 0); p.scale.set(0.075, 1.5, 0.075); t.add(p);
    const foot = mesh(CYL, black, {}, s, 0.07, 0); foot.scale.set(0.095, 0.14, 0.095); t.add(foot);
  }
  t.add(mesh(roundedBox(1.6, 0.09, 0.1, 0.02), red, {}, 0, 1.2, 0));
  t.add(mesh(roundedBox(0.08, 0.22, 0.06, 0.01), red, {}, 0, 1.33, 0));
  t.add(mesh(roundedBox(1.75, 0.08, 0.14, 0.02), red, {}, 0, 1.44, 0));
  t.add(mesh(roundedBox(1.9, 0.1, 0.17, 0.03), black, {}, 0, 1.53, 0));
  for (const s of [-1, 1]) { const tip = mesh(roundedBox(0.3, 0.09, 0.17, 0.02), black, {}, s * 1.0, 1.57, 0); tip.rotation.z = s * 0.25; t.add(tip); }
  for (let i = -2; i <= 2; i++) { // batu pijakan melewati gerbang
    const s = mesh(roundedBox(0.34, 0.05, 0.26, 0.02), pickOf(r, ["#8d9095", "#9a9ca0"]), {}, (r() - 0.5) * 0.08, 0.03, i * 0.42); s.rotation.y = r() * 0.4; g.add(s);
  }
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
function decor(g, kind, theme, r, ctx, bricks) {
  switch (kind) {
    case "kolam": if (theme === "jepang") koiPond(g, r, ctx); else pond(g, bricks, r); break;
    case "bangku": bench(g, 0, 0, 0); bush(g, -0.7, 0, 0.6, r); lantern(g, 0.7, 0, -0.6, ctx); break;
    case "bambu": bamboo(g, 0, 0, 0, r); rocks(g, 0.6, 0, 0.6, r); break;
    case "pohon":
      if (theme === "teras") { const p = mesh(POT, "#d57d56", { r: 0.75 }); p.scale.setScalar(1.35); g.add(p); tree(g, 0, 0.85, 0, r, "hijau", 0.7); }
      else { tree(g, 0, 0, 0, r, pickOf(r, ["hijau", "hijau", "oranye"]), 1.3); rocks(g, 0.7, 0, 0.6, r); bush(g, -0.6, 0, 0.7, r); }
      break;
    case "rak": plantStand(g, r); break;
    case "meja": { const s = new THREE.Group(); s.scale.setScalar(1.2); g.add(s); teaTable(s); break; }
    case "peti": { const s = new THREE.Group(); s.scale.setScalar(1.45); g.add(s); crates(s); break; }
    case "kuil": pagoda(g); break;
    case "sakura": tree(g, 0, 0, 0, r, "sakura", 1.4); lantern(g, 0.8, 0, 0.75, ctx); break;
    case "torii": torii(g, r); lantern(g, -0.95, 0, 0.75, ctx); lantern(g, 0.95, 0, 0.75, ctx); break;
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
  const ctx = { lamps: [], glows: [], flies: [], koi: [], petals: [], foam: [], hits: [], groups: {}, fallTex: null };
  world.userData = ctx;
  const r = rng(99 + lay.cols * 131 + lay.rows * 17 + theme.charCodeAt(0));
  const { cols, rows } = lay, W = cols * 3 - 1, D = rows * 3 - 1, cx = (W - 1) / 2, cz = (D - 1) / 2;
  const pos = (bx, bz) => [(bx - cx) * U, (bz - cz) * U];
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
  const white = new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 0.9 });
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
    const bigTrees = theme === "jepang" ? ["sakura", "matsu", "sakura", "matsu"] : ["hijau", "oranye", "pinus", "hijau"];
    const chosen = [];
    for (const b of back) { // pohon di blok belakang yang tinggi, saling berjauhan
      if (chosen.length >= 4) break;
      if (chosen.every((c) => Math.abs(c.x - b.x) + Math.abs(c.z - b.z) >= 4)) chosen.push(b);
    }
    chosen.forEach((b, i) => { tree(world, ...at(b), r, bigTrees[i], 0.85 + r() * 0.35); take(b); });
    if (theme === "jepang") { // gerbang torii di tepi depan sebagai pintu masuk kebun
      const gx = Math.floor(W / 2), b = blocks.get(key(gx, D));
      if (b) { const gate = new THREE.Group(); gate.position.set(pos(gx, D)[0] + U / 2, 0, pos(gx, D)[1]); world.add(gate); torii(gate, r); take(b); used.add(key(gx + 1, D)); }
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
let world = null, tileGroups = [], tiles = [], lay = null, saved = null, last = "", lastSize = "";
let selectedId = null, labels = [], sparkles = [], hovered = null, ring = null;
let editing = false, brush = null, drag = null, dropKey = null;
const bar = document.getElementById("bar"), hint = document.getElementById("hint"), tip = document.getElementById("tip");
const ringMat = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.85, depthWrite: false });

const isNight = () => lay.time === "malam" || (lay.time === "auto" && (new Date().getHours() < 6 || new Date().getHours() >= 18));
function applyTime() {
  const night = isNight(), ctx = world.userData;
  stage.classList.toggle("night", night);
  hemi.color.set(night ? 0x8a9cc8 : 0xfff3dc); hemi.groundColor.set(night ? 0x2a2630 : 0x5e5038); hemi.intensity = night ? 1.0 : 1.3;
  sun.color.set(night ? 0xa8bcff : 0xffe6c0); sun.intensity = night ? 1.3 : 2.8;
  fill.intensity = night ? 0.25 : 0.55;
  LAMP.emissiveIntensity = night ? 1.6 : 0.12;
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
  const incoming = args.layout || { theme: "taman", time: "auto", cols: 2, rows: 2, cells: {} };
  const key = JSON.stringify([tiles, incoming]);
  if (key === last) return updateRing();
  last = key;
  if (editing) return; // jangan menimpa susunan yang sedang diatur
  lay = JSON.parse(JSON.stringify(incoming));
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
  placeLamps();
  applyTime();
  updateRing();
  const size = `${lay.cols}x${lay.rows}|${lay.theme}`;
  if (size !== lastSize) { lastSize = size; fit(); }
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
  const k = editing ? (drag ? dropKey : null) : sel && sel.key;
  if (k && world.userData.groups[k]) {
    ringMat.color.set(editing ? "#a6ec7c" : "#ffffff");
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
    const on = l.tg.tile.id === selectedId || (hovered && l.tg.key === hovered) || l.el.matches(":hover");
    l.el.classList.toggle("selected", l.tg.tile.id === selectedId);
    l.el.classList.toggle("show", !!on);
  }
}
function pick(id) {
  selectedId = id;
  updateRing();
  emit({ type: "pilih", id });
}

// ---------- Bilah alat: tema, siang/malam, mode atur ----------
function chip(label, onClick, cls = "") {
  const b = document.createElement("button");
  b.className = `chip ${cls}`;
  b.textContent = label;
  b.addEventListener("click", onClick);
  return b;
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
    r2.appendChild(chip("✎ Atur kebun", () => { editing = true; saved = JSON.stringify(lay); brush = null; updateRing(); drawBar(); }));
    hint.textContent = "Seret: putar · Ctrl + gulir: zoom · Klik tanaman: detail";
    return;
  }
  const r1 = row();
  for (const d of THEMES[lay.theme].decor) r1.appendChild(chip(DECOR_NAME[d], () => { brush = brush === d ? null : d; drawBar(); }, brush === d ? "on" : ""));
  r1.appendChild(chip("🧹 Kosongkan", () => { brush = brush === "hapus" ? null : "hapus"; drawBar(); }, brush === "hapus" ? "on" : ""));
  const r2 = row();
  r2.appendChild(chip("+ Kolom", () => resizeGarden(1, 0)));
  r2.appendChild(chip("+ Baris", () => resizeGarden(0, 1)));
  r2.appendChild(chip("− Kolom", () => resizeGarden(-1, 0)));
  r2.appendChild(chip("− Baris", () => resizeGarden(0, -1)));
  const r3 = row();
  r3.appendChild(chip("Simpan", () => { editing = false; brush = null; updateRing(); drawBar(); emit({ type: "atur", layout: lay }); }, "primary"));
  r3.appendChild(chip("Batal", () => { editing = false; brush = null; lay = JSON.parse(saved); rebuild(); drawBar(); }));
  hint.textContent = brush === "hapus" ? "Klik hiasan untuk mengosongkan petaknya"
    : brush ? `Klik petak untuk menaruh ${DECOR_NAME[brush]}` : "Seret tanaman atau hiasan ke petak lain untuk memindahkan";
}
function flash(text) {
  hint.textContent = text;
  hint.classList.add("warn");
  setTimeout(() => { hint.classList.remove("warn"); drawBar(); }, 2200);
}
function resizeGarden(dc, dr) {
  const cols = lay.cols + dc, rows = lay.rows + dr;
  if (cols < 1 || rows < 1) return;
  if (cols > MAX_SIDE || rows > MAX_SIDE) return flash(`Kebun paling besar ${MAX_SIDE}×${MAX_SIDE} petak`);
  const cut = Object.entries(lay.cells).filter(([k]) => { const [c, r] = k.split(",").map(Number); return c >= cols || r >= rows; });
  if (cut.some(([, v]) => typeof v === "number")) return flash("Pindahkan dulu tanaman dari baris/kolom terakhir");
  cut.forEach(([k]) => delete lay.cells[k]);
  lay.cols = cols; lay.rows = rows;
  rebuild();
}

// Bingkai kamera menyesuaikan ukuran kebun dan lebar layar, supaya kebun tidak terpotong.
let view = { cx: 0, cy: 0, w: 10, h: 10 };
function fit() {
  camera.lookAt(controls.target);
  camera.updateMatrixWorld();
  const box = new THREE.Box3();
  world.traverse((o) => { if (o.isMesh && o.material.opacity !== 0 && o.visible) box.expandByObject(o); });
  const p = new THREE.Vector3();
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
  let h = view.h * 1.06 + 1.6; // ruang ekstra di atas untuk bilah alat
  h = Math.max(h, (view.w * 1.06) / aspect);
  camera.left = view.cx - (h * aspect) / 2; camera.right = view.cx + (h * aspect) / 2;
  camera.top = view.cy + h / 2 + 0.3; camera.bottom = view.cy - h / 2 + 0.3;
  camera.updateProjectionMatrix();
  renderer.setSize(width, HEIGHT);
}
window.addEventListener("resize", resize);

// Zoom: Ctrl + gulir atau tombol +/−. Gulir biasa tetap menggulir halaman.
function zoomBy(k) {
  camera.zoom = THREE.MathUtils.clamp(camera.zoom * k, controls.minZoom, controls.maxZoom);
  camera.updateProjectionMatrix();
}
renderer.domElement.addEventListener("wheel", (e) => {
  if (!e.ctrlKey && !e.metaKey) return;
  e.preventDefault();
  zoomBy(e.deltaY < 0 ? 1.1 : 1 / 1.1);
}, { passive: false });
for (const [label, k] of [["+", 1.25], ["−", 0.8], ["⟲", 0]]) {
  const b = document.createElement("button");
  b.className = "zoom"; b.textContent = label;
  b.title = k ? (k > 1 ? "Perbesar" : "Perkecil") : "Kembalikan tampilan";
  b.addEventListener("click", () => {
    if (k) return zoomBy(k);
    camera.position.set(14, 12.5, 14); camera.zoom = 1; controls.target.set(0, 0, 0); controls.update(); fit();
  });
  document.getElementById("zoom").appendChild(b);
}

// ---------- Klik, sorot, seret ----------
const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
let down = null;
function hitKey(e) {
  if (!world) return null;
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(mouse, camera);
  const h = ray.intersectObjects(world.userData.hits, false)[0];
  return h ? h.object.userData.key : null;
}
// Fase capture: berjalan sebelum OrbitControls, supaya menyeret isi petak tidak ikut memutar kamera.
stage.addEventListener("pointerdown", (e) => {
  if (e.target !== renderer.domElement) return;
  down = [e.clientX, e.clientY];
  if (!editing || brush) return;
  const k = hitKey(e);
  if (k && lay.cells[k] !== undefined) { drag = k; dropKey = k; controls.enabled = false; updateRing(); }
}, true);
renderer.domElement.addEventListener("pointermove", (e) => {
  const k = hitKey(e);
  if (drag) { if (k && k !== dropKey) { dropKey = k; updateRing(); } return; }
  if (k !== hovered) { hovered = k; showLabels(); }
  const v = k ? lay.cells[k] : null;
  tip.textContent = !k || editing || typeof v === "number" ? "" : v ? DECOR_NAME[v] || "" : "Bedeng kosong · klik untuk menanam";
  tip.style.left = `${e.offsetX + 14}px`; tip.style.top = `${e.offsetY + 14}px`;
  tip.classList.toggle("show", !!tip.textContent);
  renderer.domElement.style.cursor = k && (editing || typeof v !== "string") ? "pointer" : "";
});
renderer.domElement.addEventListener("pointerleave", () => { hovered = null; tip.classList.remove("show"); showLabels(); });
window.addEventListener("pointerup", (e) => {
  if (drag) {
    const from = drag, to = dropKey;
    drag = null; dropKey = null; down = null; controls.enabled = true;
    if (to && to !== from) { // tukar isi dua petak
      const a = lay.cells[from], b = lay.cells[to];
      lay.cells[to] = a;
      if (b === undefined) delete lay.cells[from]; else lay.cells[from] = b;
      rebuild();
    } else updateRing();
    return;
  }
  if (!down || e.target !== renderer.domElement || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return; // seret = putar, bukan klik
  down = null;
  const k = hitKey(e);
  if (!k) return;
  const v = lay.cells[k];
  if (editing) {
    if (!brush) return;
    if (typeof v === "number") return flash("Petak ini berisi tanaman; pindahkan dulu tanamannya");
    if (brush === "hapus") delete lay.cells[k]; else lay.cells[k] = brush;
    rebuild();
    return;
  }
  if (typeof v === "number") pick(v);
  else if (v === undefined) emit({ type: "kosong" });
});

// ---------- Animasi ----------
const clock = new THREE.Clock(), v3 = new THREE.Vector3();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.05), t = clock.elapsedTime;
  controls.update();
  if (!world) return;
  const night = isNight(), u = world.userData;
  for (const tg of tileGroups) {
    const p = tg.plant;
    p.rotation.x = Math.sin(t * 1.3 + p.userData.phase) * 0.025;
    const lift = !editing && (tg.key === hovered || tg.tile.id === selectedId) ? 0.1 : 0;
    p.position.y += (p.userData.baseY + lift - p.position.y) * 0.15;
  }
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
