// Kebun 3D bergaya diorama cozy game untuk halaman Kebunku.
// Data datang dari Streamlit (args.tiles), klik tanaman dikirim balik. Semua bentuk dibuat dari kode, tanpa model luar.
import * as THREE from "three";
import { OrbitControls } from "./three/OrbitControls.js";

const HEIGHT = 560;
const U = 1.2;        // ukuran satu blok tanah
const STEP = 0.32;    // tinggi satu undakan
const DEPTH = 1.5;    // kedalaman tanah di bawah permukaan
const STATUS = {
  sehat: { color: "#2fa865", text: "Sehat", icon: "" },
  haus: { color: "#3a8fd6", text: "Perlu disiram", icon: "💧" },
  perlu_dicek: { color: "#e8890d", text: "Perlu dicek", icon: "!" },
  siap_panen: { color: "#8cba2e", text: "Siap panen", icon: "✨" },
};

// ---------- Protokol komponen Streamlit (tanpa pustaka tambahan) ----------
const send = (type, extra) => window.parent.postMessage({ isStreamlitMessage: true, type, ...extra }, "*");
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
renderer.toneMappingExposure = 1.08;
stage.prepend(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200);
camera.position.set(14, 12.5, 14);
const controls = new OrbitControls(camera, renderer.domElement);
Object.assign(controls, { enableDamping: true, enablePan: false, enableZoom: false, minPolarAngle: 0.5, maxPolarAngle: 1.15, minZoom: 0.6, maxZoom: 3 });

scene.add(new THREE.HemisphereLight(0xfff3dc, 0x5e5038, 1.25));
const sun = new THREE.DirectionalLight(0xffe0b0, 2.7);
sun.position.set(-7, 15, 9);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.bias = -0.0006;
sun.shadow.normalBias = 0.02;
Object.assign(sun.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, near: 1, far: 50 });
scene.add(sun);
const fill = new THREE.DirectionalLight(0xc9dcff, 0.55);
fill.position.set(12, 6, -8);
scene.add(fill);

// ---------- Pembantu ----------
const mats = new Map();
function mat(hex, o = {}) {
  const key = `${hex}|${o.r ?? 0.85}|${!!o.flat}|${!!o.ds}|${o.em || ""}|${o.op ?? 1}`;
  if (!mats.has(key)) {
    mats.set(key, new THREE.MeshStandardMaterial({
      color: hex, roughness: o.r ?? 0.85, flatShading: !!o.flat, side: o.ds ? THREE.DoubleSide : THREE.FrontSide,
      emissive: o.em || "#000000", emissiveIntensity: o.em ? 1.4 : 0,
      transparent: (o.op ?? 1) < 1, opacity: o.op ?? 1, depthWrite: (o.op ?? 1) >= 1,
    }));
  }
  return mats.get(key);
}
function mesh(geo, hex, o = {}, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geo, mat(hex, o));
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

// Kotak bersudut bulat (tanpa pustaka tambahan): persegi panjang ditarik dengan bevel.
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
    g.rotateX(-Math.PI / 2);
    g.translate(0, -(h - 2 * b) / 2, 0);
    return g;
  });
}
// Daun sungguhan: garis daun melengkung, ujungnya merunduk.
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
    g.rotateX(Math.PI / 2);
    g.computeVertexNormals();
    return g;
  });
}
const SPH = new THREE.SphereGeometry(1, 14, 10);
const SPH_LO = new THREE.SphereGeometry(1, 8, 6);
const CYL = new THREE.CylinderGeometry(1, 1, 1, 10);
const ROCK = new THREE.DodecahedronGeometry(1, 0);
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
    const a = (i / n) * Math.PI * 2 + r(), top = i < 3;
    const d = top ? r() * 0.12 : size * (0.5 + r() * 0.35);
    const b = mesh(SPH, c.leaf(i), { r: 0.8 }, Math.cos(a) * d, h * (top ? 0.95 + r() * 0.15 : 0.5 + r() * 0.35), Math.sin(a) * d);
    const k = size * (top ? 0.5 : 0.38 + r() * 0.18);
    b.scale.set(k, k * 0.85, k);
    g.add(b);
  }
}
function fruitsOn(g, r, rec, h, spread, n) {
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + r() * 0.7, d = spread * (0.92 + r() * 0.2), y = h * (0.42 + r() * 0.45);
    const x = Math.cos(a) * d, z = Math.sin(a) * d, fs = rec.fs || 0.1;
    if (rec.shape === "chili") {
      const f = mesh(cached(`chili${fs}`, () => new THREE.CapsuleGeometry(fs * 0.38, fs * 2.4, 4, 8)), rec.fruit, { r: 0.35 }, x, y - fs, z);
      f.rotation.set((r() - 0.5) * 0.5, 0, (r() - 0.5) * 0.5); g.add(f);
    } else if (rec.shape === "long") {
      const f = mesh(cached(`long${fs}`, () => new THREE.CapsuleGeometry(fs * 0.55, fs * 2.6, 4, 8)), rec.fruit, { r: 0.4 }, x, y - fs, z);
      f.rotation.z = (r() - 0.5) * 0.7; g.add(f);
    } else if (rec.shape === "berry") {
      const f = mesh(cached(`berry${fs}`, () => new THREE.ConeGeometry(fs, fs * 1.6, 10)), rec.fruit, { r: 0.35 }, x, y, z);
      f.rotation.x = Math.PI; g.add(f);
    } else {
      const f = mesh(SPH, rec.fruit, { r: 0.32 }, x, y, z);
      f.scale.set(fs, fs * 0.85, fs); g.add(f);
      g.add(mesh(cached(`calyx${fs}`, () => new THREE.ConeGeometry(fs * 0.45, fs * 0.3, 5)), "#4e8a35", {}, x, y + fs * 0.85, z));
    }
  }
}
function flowersOn(g, r, hex, h, spread, n) {
  for (let i = 0; i < n; i++) {
    const a = r() * Math.PI * 2, d = spread * (0.7 + r() * 0.35), y = h * (0.55 + r() * 0.5);
    const f = new THREE.Group(); f.position.set(Math.cos(a) * d, y, Math.sin(a) * d);
    f.rotation.set(r() - 0.5, r() * 3, r() - 0.5);
    for (let k = 0; k < 5; k++) {
      const p = mesh(SPH_LO, hex, { r: 0.6 }, Math.cos((k / 5) * Math.PI * 2) * 0.06, 0, Math.sin((k / 5) * Math.PI * 2) * 0.06);
      p.scale.set(0.055, 0.02, 0.04); p.rotation.y = -(k / 5) * Math.PI * 2; f.add(p);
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
      base = shade(base, i % 2 ? "#ffffff" : "#1f3d1a", 0.08); // sedikit variasi warna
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
        addLeaf(g, leafGeo(len, rec.wid || 0.2, 0.25), c.leaf(i), (i / n) * Math.PI * 2 + r() * 0.4, (rec.tilt ?? 0.75) + r() * 0.3, 0.02 + (i % 3) * 0.03);
      }
      for (let i = 0; i < 5; i++) addLeaf(g, leafGeo(0.32, (rec.wid || 0.2) * 0.8, 0.15), c.leaf(i + 1), (i / 5) * Math.PI * 2, 1.25, 0.06);
      break;
    }
    case "blades":
      for (let i = 0; i < 16; i++) addLeaf(g, leafGeo(rec.len || 1.2, rec.wid || 0.05, 0.25), c.leaf(i), r() * Math.PI * 2, 1.2 + r() * 0.3, 0, 0.02);
      break;
    case "sword":
      for (let i = 0; i < 8; i++) {
        const len = +(0.95 + r() * 0.35).toFixed(2);
        addLeaf(g, leafGeo(len, 0.13, 0.04), i % 3 ? c.leaf(i) : shade(rec.leaf, rec.edge, 0.35), r() * Math.PI * 2, 1.38 + r() * 0.12, 0, 0.04);
      }
      break;
    case "bigleaf":
      for (let i = 0; i < 6; i++) {
        const p = new THREE.Group(); p.rotation.y = (i / 6) * Math.PI * 2 + r();
        const stem = mesh(CYL, "#557f3c", {}, 0, 0.42, 0.14); stem.scale.set(0.025, 0.85, 0.025); stem.rotation.x = 0.35; p.add(stem);
        const lf = mesh(leafGeo(0.75, 0.42, 0.18), c.leaf(i), { ds: true, r: 0.6 }, 0, 0.82, 0.24); lf.rotation.x = -0.35; p.add(lf);
        g.add(p);
      }
      break;
    case "trail":
      for (let i = 0; i < 8; i++) addLeaf(g, leafGeo(0.32, 0.18, 0.1), c.leaf(i), (i / 8) * Math.PI * 2, 0.9, 0.02);
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * Math.PI * 2 + r() * 0.3;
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
      const bar = mesh(CYL, "#b98a5a", {}, 0, 1.6, 0); bar.scale.set(0.025, 0.95, 0.025); bar.rotation.z = Math.PI / 2; g.add(bar);
      for (let i = 0; i < 20; i++) addLeaf(g, leafGeo(0.2, 0.13, 0.08), c.leaf(i), r() * Math.PI * 2, 0.3 + r() * 0.8, 0.15 + r() * 1.35, 0.02);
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

// ---------- Wadah: bedeng bata, kolam, pot ----------
const INNER = 1.85;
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
        const [x, z, ry] = [[s, -o, 0], [o, s, Math.PI / 2], [-s, o, 0], [-o, -s, Math.PI / 2]][side];
        out.push({ p: [cx + x, y, cz + z], ry, c: pickOf(rand, ["#c97f58", "#bb714d", "#d28c63", "#c27752"]) });
      }
    }
  }
  return courses * (bh + gap);
}
function capRing(g, inner, y, color) {
  const bd = 0.26, L = inner + 0.44;
  for (const [x, z, ry] of [[0, -(inner / 2 + 0.1), 0], [0, inner / 2 + 0.1, 0], [-(inner / 2 + 0.1), 0, Math.PI / 2], [inner / 2 + 0.1, 0, Math.PI / 2]]) {
    const c = mesh(roundedBox(L, 0.08, bd, 0.035), color, {}, x, y + 0.04, z); c.rotation.y = ry; g.add(c);
  }
}
function planter(g, bricks, rand) {
  const top = brickRing(bricks, 0, 0, INNER, 2, rand);
  capRing(g, INNER, top, "#dba27c");
  g.add(mesh(roundedBox(INNER + 0.02, 0.1, INNER + 0.02, 0.04), "#6b4a32", {}, 0, top - 0.07, 0));
  for (let i = 0; i < 10; i++) {
    const s = mesh(SPH_LO, "#5c3f2a", { flat: true }, (rand() - 0.5) * 1.6, top - 0.02, (rand() - 0.5) * 1.6);
    s.scale.set(0.08, 0.04, 0.07); g.add(s);
  }
  return top - 0.02;
}
function pond(g, bricks, rand) {
  const top = brickRing(bricks, 0, 0, INNER, 2, rand);
  capRing(g, INNER, top, "#dba27c");
  g.add(mesh(roundedBox(INNER, 0.06, INNER, 0.03), "#3e6f6a", {}, 0, 0.04, 0));
  g.add(mesh(roundedBox(INNER + 0.02, 0.04, INNER + 0.02, 0.02), "#73c2bd", { r: 0.12, op: 0.82, noShadow: true }, 0, top - 0.1, 0));
  for (let i = 0; i < 4; i++) { // daun teratai
    const pad = mesh(new THREE.CircleGeometry(0.17 + rand() * 0.06, 14, 0.4, Math.PI * 2 - 0.5), "#6fb04a", { ds: true }, (rand() - 0.5) * 1.3, top - 0.07, (rand() - 0.5) * 1.3);
    pad.rotation.set(-Math.PI / 2, 0, rand() * 6); g.add(pad);
  }
  const lotus = new THREE.Group(); lotus.position.set(0.35, top - 0.06, -0.3);
  for (let k = 0; k < 7; k++) {
    const p = mesh(SPH, k % 2 ? "#f4a3b8" : "#ec8aa5", { r: 0.5 }, Math.cos(k) * 0.06, 0.07, Math.sin(k) * 0.06);
    p.scale.set(0.05, 0.11, 0.035); p.rotation.set(Math.sin(k) * 0.5, k, Math.cos(k) * 0.5); lotus.add(p);
  }
  g.add(lotus);
  for (let i = 0; i < 4; i++) { // tanaman ekor kucing (cattail) di sudut
    const x = -0.7 + (i % 2) * 0.15, z = 0.55 + (i > 1 ? 0.15 : 0);
    const st = mesh(CYL, "#7d9c45", {}, x, top + 0.3, z); st.scale.set(0.015, 0.8, 0.015); g.add(st);
    g.add(mesh(cached("cattail", () => new THREE.CapsuleGeometry(0.035, 0.14, 4, 8)), "#8a5a33", { r: 0.7 }, x, top + 0.55 + i * 0.04, z));
  }
  return top;
}
const POT = new THREE.LatheGeometry([[0, 0], [0.4, 0], [0.44, 0.04], [0.53, 0.56], [0.62, 0.58], [0.64, 0.7], [0.58, 0.73], [0.52, 0.68], [0.48, 0.62], [0, 0.62]].map(([x, y]) => new THREE.Vector2(x, y)), 22);
function potOn(g, rand) {
  g.add(mesh(roundedBox(1.5, 0.08, 1.5, 0.04), "#e5dccb", {}, 0, 0.04, 0));
  const saucer = mesh(CYL, "#c56f4c", {}, 0, 0.12, 0); saucer.scale.set(0.5, 0.06, 0.5); g.add(saucer);
  g.add(mesh(POT, "#d57d56", { r: 0.75 }, 0, 0.14, 0));
  const soil = mesh(CYL, "#5e4029", {}, 0, 0.75, 0); soil.scale.set(0.49, 0.03, 0.49); g.add(soil);
  for (let k = 0; k < 14; k++) { // rumput di sekeliling alas pot
    const a = rand() * 6, d = 0.85 + rand() * 0.3;
    const tf = mesh(TUFT, pickOf(rand, ["#9fcd47", "#8abf3f", "#bddd5e"]), {}, Math.cos(a) * d, 0, Math.sin(a) * d);
    tf.rotation.set((rand() - 0.5) * 0.5, rand() * 6, (rand() - 0.5) * 0.5); g.add(tf);
  }
  return 0.76;
}
const TUFT = (() => { const g = new THREE.ConeGeometry(0.06, 0.22, 4); g.translate(0, 0.11, 0); return g; })();

// ---------- Properti kecil ----------
function lantern(parent, x, y, z, lights) {
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = Math.PI / 4;
  const stone = "#bdb5a6";
  g.add(mesh(roundedBox(0.36, 0.1, 0.36, 0.03), shade(stone, "#000000", 0.1), {}, 0, 0.05, 0));
  g.add(mesh(roundedBox(0.15, 0.34, 0.15, 0.03), stone, {}, 0, 0.27, 0));
  g.add(mesh(roundedBox(0.34, 0.06, 0.34, 0.02), stone, {}, 0, 0.47, 0));
  g.add(mesh(roundedBox(0.24, 0.2, 0.24, 0.03), "#fff1c4", { em: "#ffbf55", noShadow: true }, 0, 0.6, 0));
  const roof = mesh(new THREE.ConeGeometry(0.3, 0.2, 4), shade(stone, "#000000", 0.15), { flat: true }, 0, 0.8, 0); roof.rotation.y = Math.PI / 4; g.add(roof);
  const knob = mesh(SPH_LO, stone, {}, 0, 0.93, 0); knob.scale.setScalar(0.05); g.add(knob);
  const gl = glow(1.6); gl.position.y = 0.6; g.add(gl);
  if (lights.length < 3) {
    const l = new THREE.PointLight(0xffb34d, 3.5, 3.6, 2); l.position.y = 0.6; g.add(l); lights.push(l);
  }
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
  for (let i = 0; i < 4; i++) {
    const b = mesh(SPH, pickOf(r, ["#6fae48", "#7cbb52", "#62a242"]), { r: 0.8 }, x + (r() - 0.5) * 0.45, y + 0.2 + r() * 0.12, z + (r() - 0.5) * 0.45);
    b.scale.setScalar(0.22 + r() * 0.14); parent.add(b);
  }
}
function rocks(parent, x, y, z, r) {
  for (let i = 0; i < 3; i++) {
    const s = mesh(ROCK, pickOf(r, ["#cfc6b6", "#bdb3a2", "#d9d1c3"]), { flat: true }, x + (r() - 0.5) * 0.5, y + 0.05, z + (r() - 0.5) * 0.5);
    s.scale.set(0.12 + r() * 0.12, 0.08 + r() * 0.08, 0.12 + r() * 0.1); s.rotation.set(r(), r() * 3, r()); parent.add(s);
  }
}
function bench(parent, x, y, z) {
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = Math.PI / 4;
  g.add(mesh(roundedBox(1.0, 0.07, 0.34, 0.03), "#c99766", {}, 0, 0.36, 0));
  for (const s of [-0.4, 0.4]) g.add(mesh(roundedBox(0.08, 0.34, 0.3, 0.02), "#a87a4f", {}, s, 0.17, 0));
  parent.add(g);
}
function waterfall(world, x, z) {
  const ch = new THREE.Group(); ch.position.set(x, 0, z); world.add(ch);
  for (const s of [-1, 1]) ch.add(mesh(roundedBox(U, 0.2, 0.18, 0.05), "#d9d0bf", {}, 0, -0.08, s * (U / 2 - 0.09)));
  ch.add(mesh(roundedBox(U, 0.05, U - 0.36, 0.02), "#73c2bd", { r: 0.12, op: 0.85, noShadow: true }, 0.02, -0.1, 0));
  const spout = mesh(CYL, "#9dbc52", {}, -U / 2 - 0.05, 0.32, 0); spout.scale.set(0.05, 0.45, 0.05); spout.rotation.z = Math.PI / 2 - 0.4; ch.add(spout);
  const c = document.createElement("canvas"); c.width = 32; c.height = 128;
  const x2 = c.getContext("2d"); x2.fillStyle = "#8fd3cf"; x2.fillRect(0, 0, 32, 128);
  const r = rng(7);
  for (let i = 0; i < 40; i++) { x2.fillStyle = `rgba(255,255,255,${0.25 + r() * 0.5})`; x2.fillRect(r() * 32, r() * 128, 1 + r() * 2, 8 + r() * 22); }
  const tex = new THREE.CanvasTexture(c); tex.wrapS = tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(1, 2);
  const fallH = DEPTH + 0.6;
  const fall = new THREE.Mesh(new THREE.PlaneGeometry(U - 0.4, fallH), new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0.9, side: THREE.DoubleSide }));
  fall.rotation.y = Math.PI / 2; fall.position.set(U / 2 + 0.05, -0.1 - fallH / 2, 0); ch.add(fall);
  const foam = [];
  for (let i = 0; i < 9; i++) {
    const f = mesh(SPH_LO, "#ffffff", { r: 1 }, U / 2 + 0.1 + r() * 0.15, -0.1 - fallH, (r() - 0.5) * (U - 0.4));
    f.scale.setScalar(0.06 + r() * 0.05); f.userData.phase = r() * 6; ch.add(f); foam.push(f);
  }
  world.userData.fallTex = tex;
  world.userData.foam = foam;
}

// ---------- Pulau ----------
function buildWorld(tiles) {
  const world = new THREE.Group();
  const r = rng(1234 + tiles.length * 77);
  const slots = tiles.length + 1; // +1 kolam
  const cols = Math.max(2, Math.ceil(Math.sqrt(slots))), rows = Math.max(2, Math.ceil(slots / cols));
  const W = cols * 3 - 1, D = rows * 3 - 1; // tiap petak 2x2 blok, jarak antar petak 1 blok (jalan setapak)
  const cx = (W - 1) / 2, cz = (D - 1) / 2;
  const pos = (bx, bz) => [(bx - cx) * U, (bz - cz) * U];
  const blocks = new Map(), key = (x, z) => `${x},${z}`;
  const put = (x, z, level, type) => blocks.set(key(x, z), { x, z, level, type });

  // Kolam di pojok depan-kanan (paling terlihat), tanaman mengisi petak lainnya.
  const slotList = [];
  for (let rr = 0; rr < rows; rr++) for (let cc = 0; cc < cols; cc++) slotList.push([cc, rr]);
  const pondSlot = [cols - 1, rows - 1];
  const freeSlots = slotList.filter(([cc, rr]) => !(cc === pondSlot[0] && rr === pondSlot[1]));
  for (let x = -1; x <= W; x++) for (let z = -1; z <= D; z++) {
    const ring = x < 0 || z < 0 || x === W || z === D;
    const gap = !ring && (x % 3 === 2 || z % 3 === 2);
    let level = 0;
    if (ring && (x < 0 || z < 0)) level = r() < 0.45 ? 1 + (r() < 0.3 ? 1 : 0) : 0; // tepi belakang bertingkat
    put(x, z, level, ring ? "grass" : gap ? "path" : "slot");
  }
  for (const [x, z] of [[-1, D], [W, -1]]) if (r() < 0.6) blocks.delete(key(x, z)); // sudut tidak rata
  for (let x = -1; x <= W; x++) if (r() < 0.55) put(x, -2, 1 + Math.floor(r() * 3), "grass"); // lapisan belakang lebih tinggi
  for (let z = -1; z <= D; z++) if (r() < 0.55) put(-2, z, 1 + Math.floor(r() * 3), "grass");
  const pondBz = pondSlot[1] * 3;
  const chan = [W, pondBz + 1]; // aliran dari kolam ke tepi pulau → air terjun
  put(chan[0], chan[1], 0, "channel");
  for (const z of [pondBz, pondBz + 2]) if (z <= D && r() < 0.8) put(W + 1, z, 0, "grass");

  // Tanah: tutup rumput bersudut bulat + kolom tanah bergradasi (instanced supaya ringan)
  const dirtGeo = cached("dirt", () => {
    const g = new THREE.BoxGeometry(U, 1, U); g.translate(0, -0.5, 0);
    const p = g.attributes.position, col = [], top = new THREE.Color("#c4925f"), bot = new THREE.Color("#6f4f33"), t = new THREE.Color();
    for (let i = 0; i < p.count; i++) { t.copy(bot).lerp(top, p.getY(i) + 1); col.push(t.r, t.g, t.b); }
    g.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
    return g;
  });
  const caps = [], dirts = [], tufts = [], bricks = [], stones = [], flowers = [];
  for (const b of blocks.values()) {
    const [x, z] = pos(b.x, b.z), top = b.level * STEP;
    const dirtTop = b.type === "channel" ? -0.13 : top - 0.26;
    dirts.push({ p: [x, dirtTop, z], s: [1, dirtTop + DEPTH, 1], c: pickOf(r, ["#ffffff", "#f2ece6", "#ece2d8"]) });
    if (b.type !== "channel") caps.push({ p: [x, top - 0.15, z], c: b.type === "path" ? pickOf(r, ["#c3dc6a", "#bcd866"]) : pickOf(r, ["#a6cf4b", "#9bc846", "#b3d757", "#a2c94a"]) });
    if (b.type === "grass" || b.type === "path") {
      const n = b.type === "path" ? 10 : 30;
      for (let i = 0; i < n; i++) {
        tufts.push({ p: [x + (r() - 0.5) * U * 0.9, top, z + (r() - 0.5) * U * 0.9], rx: (r() - 0.5) * 0.5, ry: r() * 6, rz: (r() - 0.5) * 0.5, s: [1, 0.6 + r() * 0.8, 1], c: pickOf(r, ["#a3cf49", "#93c443", "#b6d955", "#8aba3f", "#c2de63"]) });
      }
      if (b.type === "path" && r() < 0.45) stones.push({ p: [x + (r() - 0.5) * 0.2, top + 0.02, z + (r() - 0.5) * 0.2], ry: r() * 3, s: [0.42 + r() * 0.1, 1, 0.36 + r() * 0.1], c: pickOf(r, ["#d8cdb8", "#cfc3ad", "#e0d6c3"]) });
      if (b.type === "grass" && r() < 0.35) for (let i = 0; i < 3; i++) flowers.push({ p: [x + (r() - 0.5) * 0.9, top + 0.1, z + (r() - 0.5) * 0.9], s: [0.05, 0.05, 0.05], c: pickOf(r, ["#ffffff", "#ffd3e2", "#fff0a0", "#d8c8ff"]) });
    }
  }
  const white = new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 0.9 });
  world.add(instanced(roundedBox(U * 0.99, 0.3, U * 0.99, 0.09), white, caps));
  world.add(instanced(dirtGeo, new THREE.MeshStandardMaterial({ color: "#ffffff", roughness: 1, vertexColors: true }), dirts));
  world.add(instanced(TUFT, white, tufts));
  world.add(instanced(roundedBox(1, 0.06, 1, 0.025), white, stones));
  world.add(instanced(SPH_LO, white, flowers));
  waterfall(world, ...pos(chan[0], chan[1]));

  // Petak tanaman, kolam, dan petak hiasan
  const tileGroups = [], lights = [];
  const placeAt = ([cc, rr]) => { const [x, z] = pos(cc * 3 + 0.5, rr * 3 + 0.5), g = new THREE.Group(); g.position.set(x, 0, z); world.add(g); return g; };
  const addBricks = (list, g) => list.forEach((b) => bricks.push({ ...b, p: [b.p[0] + g.position.x, b.p[1], b.p[2] + g.position.z] }));
  tiles.forEach((t, i) => {
    const g = placeAt(freeSlots[i]), rand = rng(t.id * 31 + 5), local = [];
    const top = recipe(t).pot ? potOn(g, rand) : planter(g, local, rand);
    addBricks(local, g);
    const plant = buildPlant(t);
    plant.position.y = top;
    plant.userData = { phase: i * 1.7, baseY: top };
    g.add(plant);
    const hitbox = new THREE.Mesh(new THREE.BoxGeometry(2.3, 2.2, 2.3), new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }));
    hitbox.position.y = 1.1;
    g.add(hitbox);
    tileGroups.push({ tile: t, group: g, plant, hitbox });
  });
  { const g = placeAt(pondSlot), local = []; pond(g, local, rng(99)); addBricks(local, g); }
  freeSlots.slice(tiles.length).forEach((slot, k) => { // petak kosong jadi taman kecil
    const g = placeAt(slot);
    if (k % 2 === 0) { bench(g, 0, 0, 0); bush(g, -0.7, 0, 0.6, r); lantern(g, 0.7, 0, -0.6, lights); }
    else { bamboo(g, 0, 0, 0, r); rocks(g, 0.6, 0, 0.6, r); }
  });
  world.add(instanced(roundedBox(0.32, 0.15, 0.2, 0.035), white, bricks));

  // Properti di tepi: bambu di blok tertinggi belakang, lentera, semak, batu
  const used = new Set();
  const edge = [...blocks.values()].filter((b) => b.type === "grass");
  const back = edge.filter((b) => b.x < 0 || b.z < 0).sort((a, b2) => b2.level - a.level);
  if (back[0]) { const [x, z] = pos(back[0].x, back[0].z); bamboo(world, x, back[0].level * STEP, z, r); used.add(key(back[0].x, back[0].z)); }
  for (const [lx, lz] of [[-1, Math.floor(D / 2)], [Math.floor(W / 2), -1], [-1, D - 1], [W, pondBz - 1]]) {
    const b = blocks.get(key(lx, lz));
    if (!b || b.type !== "grass" || used.has(key(lx, lz))) continue;
    const [x, z] = pos(lx, lz); lantern(world, x, b.level * STEP, z, lights); used.add(key(lx, lz));
  }
  for (const b of edge) {
    if (used.has(key(b.x, b.z))) continue;
    const [x, z] = pos(b.x, b.z), y = b.level * STEP, k = r();
    if (k < 0.22) bush(world, x, y, z, r);
    else if (k < 0.36) rocks(world, x, y, z, r);
  }

  // Kunang-kunang
  const flies = [];
  for (let i = 0; i < 26; i++) {
    const f = glow(0.32, "#fff1a8");
    f.userData = { base: new THREE.Vector3((r() - 0.5) * W * U, 0.6 + r() * 2.2, (r() - 0.5) * D * U), phase: r() * 10, speed: 0.4 + r() * 0.6 };
    world.add(f); flies.push(f);
  }
  world.userData.flies = flies;
  world.userData.lights = lights;
  return { world, tileGroups };
}

// ---------- Render dari data ----------
let world = null, last = "", selectedId = null, labels = [], sparkles = [], tileGroups = [], hovered = null;

function render(args) {
  const tiles = args.tiles || [];
  selectedId = args.selected ?? null;
  const key = JSON.stringify(tiles);
  if (key === last) return updateSelection();
  last = key;
  if (world) scene.remove(world);
  labels.forEach((l) => l.el.remove());
  labels = []; sparkles = [];

  ({ world, tileGroups } = buildWorld(tiles));
  world.updateMatrixWorld(true);
  for (const tg of tileGroups) {
    const t = tg.tile;
    if (t.status === "siap_panen") for (let k = 0; k < 4; k++) {
      const s = glow(0.28, "#fff4b0");
      s.userData = { phase: k * 1.6 };
      tg.group.add(s); sparkles.push(s);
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
  scene.add(world);
  updateSelection();
  fit();
}

let ring = null;
function updateSelection() {
  if (ring) { ring.parent && ring.parent.remove(ring); ring = null; }
  const tg = tileGroups.find((x) => x.tile.id === selectedId);
  if (tg) {
    ring = new THREE.Mesh(new THREE.RingGeometry(1.42, 1.56, 40), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.85, depthWrite: false }));
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.03;
    tg.group.add(ring);
  }
  showLabels();
}
function showLabels() { // nama muncul saat disorot atau dipilih; ikon status selalu tampil
  for (const l of labels) {
    l.el.classList.toggle("selected", l.tg.tile.id === selectedId);
    l.el.classList.toggle("show", l.tg.tile.id === selectedId || l.tg === hovered || l.el.matches(":hover"));
  }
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
  world.updateMatrixWorld(true);
  const box = new THREE.Box3();
  world.traverse((o) => { if (o.isMesh && o.material.opacity !== 0) box.expandByObject(o); });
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
  let h = view.h * 1.06 + 0.8;
  h = Math.max(h, (view.w * 1.06) / aspect);
  camera.left = view.cx - (h * aspect) / 2; camera.right = view.cx + (h * aspect) / 2;
  camera.top = view.cy + h / 2 + 0.25; camera.bottom = view.cy - h / 2 + 0.25;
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

// ---------- Klik & sorot ----------
const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
let down = null;
renderer.domElement.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; });
renderer.domElement.addEventListener("pointermove", (e) => {
  const h = hit(e);
  if (h !== hovered) { hovered = h; showLabels(); }
  renderer.domElement.style.cursor = hovered ? "pointer" : "";
});
renderer.domElement.addEventListener("pointerup", (e) => {
  if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return; // seret = putar, bukan klik
  const tg = hit(e);
  if (tg) pick(tg.tile.id);
});
function hit(e) {
  const rect = renderer.domElement.getBoundingClientRect();
  mouse.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
  ray.setFromCamera(mouse, camera);
  const h = ray.intersectObjects(tileGroups.map((x) => x.hitbox), false)[0];
  return h ? tileGroups.find((x) => x.hitbox === h.object) : null;
}

// ---------- Animasi ----------
const clock = new THREE.Clock(), v = new THREE.Vector3();
renderer.setAnimationLoop(() => {
  const t = clock.getElapsedTime();
  controls.update();
  for (const tg of tileGroups) {
    const p = tg.plant;
    p.rotation.x = Math.sin(t * 1.3 + p.userData.phase) * 0.025;
    const lift = tg === hovered || tg.tile.id === selectedId ? 0.1 : 0;
    p.position.y += (p.userData.baseY + lift - p.position.y) * 0.15;
  }
  sparkles.forEach((s, i) => {
    const k = t * 1.2 + s.userData.phase;
    s.position.set(Math.cos(k) * 0.75, 1.5 + Math.sin(k * 1.7) * 0.3, Math.sin(k) * 0.75);
    s.material.opacity = 0.6 + Math.sin(t * 4 + i) * 0.4;
  });
  if (world) {
    const u = world.userData;
    if (u.fallTex) u.fallTex.offset.y = (u.fallTex.offset.y + 0.02) % 1;
    for (const f of u.foam || []) f.position.y = -0.1 - (DEPTH + 0.6) + Math.abs(Math.sin(t * 3 + f.userData.phase)) * 0.12;
    for (const f of u.flies || []) {
      const d = f.userData, k = t * d.speed + d.phase;
      f.position.set(d.base.x + Math.sin(k) * 0.6, d.base.y + Math.sin(k * 1.3) * 0.3, d.base.z + Math.cos(k * 0.8) * 0.6);
      f.material.opacity = 0.35 + Math.max(0, Math.sin(k * 2.3)) * 0.65;
    }
    (u.lights || []).forEach((l, i) => { l.intensity = 3.2 + Math.sin(t * 6 + i * 2) * 0.25 + Math.sin(t * 13 + i) * 0.15; });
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
