// Pemanggil API AirBloom (FastAPI). Semua kesalahan dilempar sebagai Error dengan pesan berbahasa Indonesia.
async function req(path, { json, ...opts } = {}) {
  if (json !== undefined) {
    opts.body = JSON.stringify(json);
    opts.headers = { "Content-Type": "application/json" };
  }
  let r;
  try {
    r = await fetch(path, opts);
  } catch {
    throw new Error("Server AirBloom tidak bisa dihubungi. Pastikan API sudah jalan.");
  }
  const body = await r.json().catch(() => null);
  if (body === null) throw new Error("Server AirBloom tidak bisa dihubungi. Pastikan API sudah jalan.");
  if (!r.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Isian belum lengkap atau tidak valid.");
  return body;
}

export const api = {
  garden: () => req("/api/garden"),
  meta: () => req("/api/meta"),
  catalog: (params = {}) => req("/api/catalog?" + new URLSearchParams(params)),
  guide: (id) => req(`/api/catalog/${id}/guide`),
  addPlant: (plant_id, nickname, started_on) => req("/api/garden/plants", { method: "POST", json: { plant_id, nickname, started_on } }),
  removePlant: (id) => req(`/api/garden/plants/${id}`, { method: "DELETE" }),
  addEntry: (id, form) => req(`/api/garden/plants/${id}/entries`, { method: "POST", body: form }),
  saveLayout: (layout) => req("/api/garden/layout", { method: "PUT", json: layout }),
  diagnose: (form) => req("/api/diagnose", { method: "POST", body: form }),
  saveDiagnosis: (form) => req("/api/diagnose/save", { method: "POST", body: form }),
  ask: (question, garden_plant_id) => req("/api/ask", { method: "POST", json: { question, garden_plant_id } }),
  criteria: (story) => req("/api/criteria", { method: "POST", json: { story } }),
  recommend: (criteria) => req("/api/recommend", { method: "POST", json: { criteria } }),
};
