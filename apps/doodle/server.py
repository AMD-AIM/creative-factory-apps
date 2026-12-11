"""Doodle web server: draw on a canvas, get a styled painting from one Radeon GPU in about a second."""

import base64
import io
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

from engine import CLIP_CONFIDENT, STYLES, Engine, pick_device, scribble_map
from labels import LABELS

FREE = "free"

ROOT = Path(__file__).parent

# The Content-Security-Policy that Creative Factory's entry adds to every response.
CF_CSP = (
    "sandbox allow-scripts allow-forms; default-src 'self'; img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; "
    "frame-src 'none'; form-action 'self'"
)

state = {}


@asynccontextmanager
async def lifespan(app):
    engine = Engine(pick_device())
    print(f"engine on {engine.device_name} (pci bus {engine.pci_bus}); warming up...", flush=True)
    print("warmup seconds per style:", engine.warmup(), flush=True)
    state.update(engine=engine)
    print("ready", flush=True)
    yield


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

if os.environ.get("DOODLE_DEV_CSP") == "1":
    # Local self-test under Creative Factory's headers. The sandboxed page has an opaque origin, so its fetches are CORS.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def cf_csp(request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CF_CSP
        return response


class GenerateRequest(BaseModel):
    sketch: str
    style: str
    seed: int
    subject: str | None = None  # a LABELS key or FREE once the visitor picks; None lets CLIP decide


def decode_data_url(data_url):
    raw = base64.b64decode(data_url.split(",", 1)[1])
    image = Image.open(io.BytesIO(raw))
    if image.mode == "RGBA":
        flat = Image.new("RGB", image.size, "white")
        flat.paste(image, mask=image.getchannel("A"))
        return flat
    return image.convert("RGB")


def jpeg_bytes(image, quality=80):
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


@app.get("/", response_class=HTMLResponse)
def index():
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/options")
def options():
    engine = state["engine"]
    return {
        "device": engine.device_name,
        "styles": [{"key": k, "label": v[0]} for k, v in STYLES.items()],
    }


@app.post("/api/generate")
def generate(req: GenerateRequest):
    if req.style not in STYLES or req.subject not in (None, FREE, *LABELS):
        raise HTTPException(400, "unknown style or subject")
    sketch = decode_data_url(req.sketch)
    control = scribble_map(sketch)
    if control is None:
        raise HTTPException(400, "empty canvas")
    engine = state["engine"]
    guesses = engine.classify(sketch)
    if req.subject is None:
        top, prob = guesses[0]
        subject = top if prob >= CLIP_CONFIDENT else FREE
    else:
        subject = req.subject
    art, seconds = engine.generate(control, None if subject == FREE else subject, req.style, req.seed)
    return {
        "seconds": round(seconds, 3),
        "image": "data:image/jpeg;base64," + base64.b64encode(jpeg_bytes(art)).decode(),
        "guesses": [{"key": k, "label": LABELS[k], "prob": round(p, 3)} for k, p in guesses],
        "subject": subject,
        "subject_label": LABELS.get(subject, "自由发挥"),
    }
