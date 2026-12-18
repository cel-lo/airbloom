"""API AirBloom untuk frontend React. Semua logika AI dan data tetap di paket airbloom/.

Jalankan: .venv\\Scripts\\python -m uvicorn api.main:app --port 8000
Kalau web/dist sudah dibangun (npm run build), API ini juga menyajikan tampilannya di http://localhost:8000.
"""
import io
import json
import re
import threading
from contextlib import asynccontextmanager
from datetime import date
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from airbloom import services
from airbloom.disease import MSG_UNSUPPORTED
from airbloom.garden import ENTRY_KINDS, MAX_PHOTO_BYTES, GardenError, normalize_photo
from airbloom.garden3d import load_layout, plant_status, scene_tiles, update_layout
from airbloom.kb import GROUPS, LIGHTS, LOCATIONS
from airbloom.rag.llm import get_llm_chain
from airbloom.rec.criteria import FIELDS, extract_criteria, missing_required, validate_criteria
from airbloom.rec.explain import explain
from airbloom.rec.rank import recommend as rank
from airbloom.reminders import watering_status

def warm_local(chain) -> None:
    """Muat otak lokal (Ollama) ke RAM, juga saat Gemini otak utama: kalau kuota Gemini habis, cadangannya sudah siap."""
    for llm in chain:
        if hasattr(llm, "warm"):
            try:
                llm.warm()
            except Exception:  # Ollama mati: biar Tanya Master yang memberi tahu saat dipakai
                pass
            return


def warm_brain():
    threading.Thread(target=lambda: warm_local(get_llm_chain()), daemon=True).start()


@asynccontextmanager
async def lifespan(_app):
    warm_brain()
    yield


app = FastAPI(title="AirBloom API", lifespan=lifespan)
PHOTO_NAME = re.compile(r"^[0-9a-f]{32}\.jpg$")
REQUIRED_NAMES = {"location": "tempat menanam", "light": "cahaya"}


# ---------- Muatan bersama (disimpan sampai server dimulai ulang) ----------
@lru_cache
def _catalog(data: str):
    return services.load_catalog(Path(data))


def get_catalog():
    catalog, problems = _catalog(str(services.data_dir()))
    if problems:
        raise HTTPException(503, "Data tanaman bermasalah: " + "; ".join(problems))
    return catalog


@lru_cache
def _model(model_dir: str, data: str):
    return services.load_disease_model(Path(model_dir), Path(data))


@lru_cache
def _retriever(data: str, rag: str, embed: str):
    return services.load_retriever(Path(data), Path(rag), embed)


def assistant():
    data, rag, embed = services.rag_settings()
    return services.make_assistant(get_catalog(), *_retriever(str(data), str(rag), embed))


# ---------- Bentuk JSON ----------
def src(s) -> dict:
    return {"title": s.title, "url": s.url}


def plant_json(p) -> dict:
    return {"id": p.id, "name": p.local_name, "scientific": p.scientific_name, "group": p.group,
            "group_label": GROUPS[p.group], "locations": [LOCATIONS[x] for x in p.locations],
            "lights": [LIGHTS[x] for x in p.lights], "difficulty": p.difficulty,
            "days_to_harvest": p.days_to_harvest, "photo_check": p.supported_by_disease_model}


def entry_json(e) -> dict:
    return {"id": e.id, "kind": e.kind, "kind_label": ENTRY_KINDS[e.kind], "on": e.on.isoformat(), "note": e.note,
            "photo": f"/api/photos/{Path(e.photo_path).name}" if e.photo_path else None}


def store_plant(gp_id: int):
    gp = services.get_store().get_plant(gp_id)
    if gp is None:
        raise HTTPException(404, "Tanaman ini tidak ada di Kebunku.")
    return gp


async def read_photo(photo: UploadFile) -> bytes:
    data = await photo.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "Foto terlalu besar (maksimal 10 MB).")
    return data


# ---------- Katalog ----------
@app.get("/api/meta")
def meta():
    return {"groups": GROUPS, "locations": LOCATIONS, "lights": LIGHTS,
            "entry_kinds": {k: v for k, v in ENTRY_KINDS.items() if k != "cek_foto"},
            "brains": [llm.name for llm in get_llm_chain()]}


@app.get("/api/catalog")
def catalog(q: str = "", group: str | None = None, location: str | None = None, light: str | None = None):
    return [plant_json(p) for p in get_catalog().search(q, group or None, location or None, light or None)]


@app.get("/api/catalog/{plant_id}/guide")
def guide(plant_id: str):
    if get_catalog().get(plant_id) is None:
        raise HTTPException(404, "Tanaman tidak ada di katalog.")
    return [{"title": s.title, "text": s.text, "sources": [src(x) for x in s.sources]}
            for s in get_catalog().guide(plant_id).sections]


# ---------- Kebunku ----------
@app.get("/api/garden")
def garden():
    catalog, store, today = get_catalog(), services.get_store(), date.today()
    plants = store.list_plants()
    entries = {p.id: store.entries(p.id) for p in plants}
    out = []
    for gp in plants:
        plant, es = catalog.get(gp.plant_id), entries[gp.id]
        w = watering_status(plant, gp, es, today) if plant else None
        photos = [e for e in es if e.photo_path]
        out.append({
            "id": gp.id, "plant_id": gp.plant_id, "nickname": gp.nickname, "started_on": gp.started_on.isoformat(),
            "age_days": (today - gp.started_on).days, "status": plant_status(plant, gp, es, today),
            "plant": plant_json(plant) if plant else None,
            "watering": {"message": w.message, "days_overdue": w.days_overdue,
                         "next_on": w.next_on.isoformat() if w.next_on else None} if w else None,
            "cover": entry_json(photos[0])["photo"] if photos else None,
            "entries": [entry_json(e) for e in es]})
    ids = [p.id for p in plants]
    return {"today": today.isoformat(), "plants": out,
            "tiles": scene_tiles([(p, catalog.get(p.plant_id), entries[p.id]) for p in plants], today),
            "layout": load_layout(store.root, ids)}


class NewPlant(BaseModel):
    plant_id: str
    nickname: str = Field(max_length=60)
    started_on: date | None = None


@app.post("/api/garden/plants")
def add_plant(body: NewPlant):
    if get_catalog().get(body.plant_id) is None:
        raise HTTPException(400, "Tanaman tidak ada di katalog.")
    try:
        return {"id": services.get_store().add_plant(body.plant_id, body.nickname.strip() or body.plant_id,
                                                     body.started_on or date.today())}
    except GardenError as e:
        raise HTTPException(400, str(e))


@app.delete("/api/garden/plants/{gp_id}")
def remove_plant(gp_id: int):
    store_plant(gp_id)
    services.get_store().remove_plant(gp_id)
    return {"ok": True}


def save_entry(gp_id: int, kind: str, on: date, note: str, photo: bytes | None):
    store_plant(gp_id)
    try:
        return {"id": services.get_store().add_entry(gp_id, kind, on, note[:2000], photo)}
    except GardenError as e:
        raise HTTPException(400, str(e))


@app.post("/api/garden/plants/{gp_id}/entries")
async def add_entry(gp_id: int, kind: str = Form(...), on: date = Form(...), note: str = Form(""),
                    photo: UploadFile | None = File(None)):
    data = await read_photo(photo) if photo and photo.filename else None
    return save_entry(gp_id, kind, on, note, data)


@app.put("/api/garden/layout")
def put_layout(raw: dict):
    store = services.get_store()
    return update_layout(store.root, raw, [p.id for p in store.list_plants()])


@app.get("/api/photos/{name}")
def photo(name: str):
    path = services.get_store().root / "photos" / name
    if not PHOTO_NAME.match(name) or not path.is_file():
        raise HTTPException(404, "Foto tidak ditemukan.")
    return FileResponse(path, media_type="image/jpeg")


# ---------- Cek foto daun ----------
def run_diagnose(gp_id: int, data: bytes) -> dict:
    gp = store_plant(gp_id)
    plant = get_catalog().get(gp.plant_id)
    if not (plant and plant.supported_by_disease_model):
        return {"status": "unsupported", "message": MSG_UNSUPPORTED, "top": []}
    model, problem = _model(str(services.model_dir()), str(services.data_dir()))
    if problem:
        raise HTTPException(503, problem)
    try:
        jpeg = normalize_photo(data)
    except GardenError as e:
        raise HTTPException(400, str(e))
    d = model.diagnose(Image.open(io.BytesIO(jpeg)), gp.plant_id)
    best = d.top[0][0]
    return {"status": d.status, "message": d.message,
            "top": [{"name": c.name, "prob": p, "healthy": c.healthy} for c, p in d.top],
            "summary": best.summary if d.status == "ok" else "",
            "actions": list(best.actions) if d.status == "ok" else [],
            "sources": [src(s) for s in best.sources] if d.status == "ok" else []}


@app.post("/api/diagnose")
async def diagnose(garden_plant_id: int = Form(...), photo: UploadFile = File(...)):
    return run_diagnose(garden_plant_id, await read_photo(photo))


@app.post("/api/diagnose/save")
async def save_diagnosis(garden_plant_id: int = Form(...), note: str = Form(...), photo: UploadFile = File(...)):
    return save_entry(garden_plant_id, "cek_foto", date.today(), note, await read_photo(photo))


# ---------- Tanya Master ----------
class Turn(BaseModel):
    q: str = Field(max_length=1000)
    a: str = Field(max_length=4000)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    garden_plant_id: int | None = None
    history: list[Turn] = Field(default=[], max_length=6)  # percakapan sebelumnya; tidak disimpan di server


def _ask_args(body: Question):
    plant, entries = None, []
    if body.garden_plant_id is not None:
        gp = store_plant(body.garden_plant_id)
        plant, entries = get_catalog().get(gp.plant_id), services.get_store().entries(gp.id)
    return body.question, plant, entries, [(t.q, t.a) for t in body.history]


def answer_json(a) -> dict:
    return {"status": a.status, "text": a.text, "brain": a.brain, "seconds": round(a.seconds, 1),
            "chunks": [{"title": c.title, "sources": [src(s) for s in c.sources]} for c in a.chunks]}


@app.post("/api/ask")
def ask(body: Question):
    return answer_json(assistant().answer(*_ask_args(body)))


@app.post("/api/ask/stream")
def ask_stream(body: Question):
    """Jawaban dikirim sepotong demi sepotong (satu JSON per baris) supaya teks muncul sambil diketik."""
    args, master = _ask_args(body), assistant()

    def events():
        for kind, value in master.stream(*args):
            event = {"type": "done", **answer_json(value)} if kind == "done" else {"type": kind, "text": value}
            yield json.dumps(event, ensure_ascii=False) + "\n"
    return StreamingResponse(events(), media_type="application/x-ndjson")


# ---------- Saran tanaman ----------
class Story(BaseModel):
    story: str = Field(min_length=1, max_length=2000)


@app.post("/api/criteria")
def criteria(body: Story):
    llms = get_llm_chain()
    result = extract_criteria(body.story, llms)  # cerita tidak disimpan ke disk
    c = result.criteria
    return {"criteria": {f: getattr(c, f) for f in FIELDS}, "brain": result.brain,
            "simple": bool(llms) and result.brain == "kata-kunci"}


class CriteriaIn(BaseModel):
    criteria: dict


@app.post("/api/recommend")
def recommend(body: CriteriaIn):
    c, _ = validate_criteria(body.criteria)
    missing = missing_required(c)
    if missing:
        return {"missing": [REQUIRED_NAMES[m] for m in missing], "items": [], "limiting": []}
    catalog = get_catalog()
    rec = rank(catalog.plants, c)
    reasons, _ = explain(rec.items, get_llm_chain())
    return {"missing": [], "limiting": list(rec.limiting), "total": len(catalog.plants),
            "items": [{**plant_json(s.plant), "score": s.score, "reason": reasons[s.plant.id]} for s in rec.items]}


# ---------- Tampilan ----------
ROOT = Path(__file__).resolve().parents[1]
app.mount("/kebun3d", StaticFiles(directory=ROOT / "app" / "components" / "kebun3d", html=True), name="kebun3d")
if (ROOT / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True), name="web")

