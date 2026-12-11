"""Doodle web server: draw on a canvas, get a styled painting from one Radeon GPU in about a second."""

import base64
import io
import os
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal

import torch
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

from engine import (
    CLIP_CONFIDENT,
    SEASONAL_UNTIL,
    KLEIN_ENABLED,
    STYLES,
    Engine,
    KleinEngine,
    listed_styles,
    pick_device,
    scribble_map,
)
from labels import LABELS

FREE = "free"

ROOT = Path(__file__).parent

# The Content-Security-Policy that Creative Factory's entry adds to every response.
CF_CSP = (
    "sandbox allow-scripts allow-forms; default-src 'self'; img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; "
    "frame-src 'none'; form-action 'self'"
)

# A 768x768 canvas PNG of strokes is well under 200 KB; this leaves room and still rejects junk early.
MAX_SKETCH_CHARS = 2_000_000
MAX_BODY_BYTES = MAX_SKETCH_CHARS + 4096
MAX_SIDE = 1024

SDXL, KLEIN = "sdxl-lightning", "flux2-klein"
# pause_ms: how long the page waits after the last stroke before painting, so a slow model is not
# asked for every stroke of a drawing in progress.
MODELS = {
    SDXL: {"vendor": "ByteDance", "label": "SDXL-Lightning", "desc": "画一笔就出一张", "pause_ms": 0},
    KLEIN: {"vendor": "Black Forest Labs", "label": "FLUX.2 [klein] 4B", "desc": "细节更多，停笔 1 秒后出图",
            "pause_ms": 1000},
}


class Line:
    """First come, first served for one engine. At most `limit` requests run or wait; the rest get 503 at once.

    Waiting requests hold a server thread, so the limits also keep /health answering under load.
    """

    def __init__(self, limit):
        self.limit = limit
        self.cond = threading.Condition()
        self.queue = []  # (marker, ticket); the head is running

    def ahead(self, ticket):
        with self.cond:
            return next((i for i, (_, t) in enumerate(self.queue) if t == ticket), None)

    @contextmanager
    def turn(self, ticket=None):
        me = object()
        with self.cond:
            if len(self.queue) >= self.limit:
                raise HTTPException(503, "busy")
            self.queue.append((me, ticket))
            self.cond.wait_for(lambda: self.queue[0][0] is me)
        try:
            yield
        finally:
            with self.cond:
                self.queue.pop(0)
                self.cond.notify_all()


lines = {SDXL: Line(8), KLEIN: Line(6)}
state = {}
painters = {}


@asynccontextmanager
async def lifespan(app):
    engine = Engine(pick_device())
    print(f"SDXL-Lightning on {engine.device_name} (pci bus {engine.pci_bus}); warming up...", flush=True)
    print("warmup seconds per style:", engine.warmup(), flush=True)
    state.update(engine=engine)
    painters[SDXL] = engine
    if KLEIN_ENABLED:
        started = time.perf_counter()
        klein = KleinEngine(int(os.environ.get("DOODLE_KLEIN_GPU", engine.device_index)))
        print(f"FLUX.2 klein on {klein.device_name} (pci bus {klein.pci_bus}), loaded in "
              f"{time.perf_counter() - started:.0f} s", flush=True)
        props = torch.cuda.get_device_properties(klein.device)
        if props.pci_bus_id == engine.pci_bus and props.total_memory < 40 * 2**30:
            # Both models fit on a 32 GB card, but painting at once with both models' cached blocks kept can run out.
            klein.gpu.shutdown()
            klein.gpu = engine.gpu
            engine.release_cache = klein.release_cache = True
            print("both models take turns on one GPU thread", flush=True)
        print("FLUX.2 klein warmup seconds:", klein.warmup(), flush=True)
        painters[KLEIN] = klein
    print("ready", flush=True)
    yield


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.middleware("http")
async def limit_body(request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > MAX_BODY_BYTES:
        return JSONResponse({"detail": "request too large"}, status_code=413)
    return await call_next(request)


if os.environ.get("DOODLE_DEV_CSP") == "1":
    # Local self-test under Creative Factory's headers. The sandboxed page has an opaque origin, so its fetches are CORS.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def cf_csp(request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CF_CSP
        return response


class GenerateRequest(BaseModel):
    sketch: str = Field(max_length=MAX_SKETCH_CHARS)
    style: str = Field(max_length=32)
    seed: int = Field(ge=0, lt=2**31)
    # A LABELS key or FREE once the visitor picks; None lets CLIP decide.
    subject: str | None = Field(None, max_length=32)
    model: Literal[SDXL, KLEIN] = SDXL
    # Random per request, so the page can ask its place in line.
    ticket: str | None = Field(None, pattern=r"^[a-z0-9]{6,24}$")


def decode_sketch(data_url):
    """The canvas PNG as RGB on white. Rejects anything else before decoding pixels."""
    head, _, body = data_url.partition(",")
    if head != "data:image/png;base64":
        raise HTTPException(400, "sketch must be a PNG data URL")
    try:
        image = Image.open(io.BytesIO(base64.b64decode(body, validate=True)), formats=["PNG"])
        if not (0 < image.width <= MAX_SIDE and 0 < image.height <= MAX_SIDE):
            raise HTTPException(400, "sketch too large")
        image.load()
    except (ValueError, OSError):
        raise HTTPException(400, "unreadable sketch") from None
    if image.mode in ("RGBA", "LA"):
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
async def health():
    return {"ok": True}


@app.get("/api/options")
async def options():
    return {
        "device": state["engine"].device_name,
        # Limited styles first; the page starts on the first one.
        "styles": [{"key": k, "label": STYLES[k][0], "limited": k in SEASONAL_UNTIL}
                   for k in sorted(listed_styles(), key=lambda k: k not in SEASONAL_UNTIL)],
        "models": [{"key": k, **v} for k, v in MODELS.items() if k in painters],
    }


@app.get("/api/queue")
async def queue(model: str = "", ticket: str = ""):
    return {"ahead": lines[model].ahead(ticket) if model in lines else None}


@app.post("/api/generate")
def generate(req: GenerateRequest):
    if req.style not in STYLES or req.subject not in (None, FREE, *LABELS):
        raise HTTPException(400, "unknown style or subject")
    if req.model not in painters:
        raise HTTPException(400, f"{req.model} is off")
    sketch = decode_sketch(req.sketch)
    control = scribble_map(sketch)
    if control is None:
        raise HTTPException(400, "empty canvas")
    engine = state["engine"]
    with lines[req.model].turn(req.ticket):
        guesses = engine.classify(sketch)
        if req.subject is None:
            top, prob = guesses[0]
            subject = top if prob >= CLIP_CONFIDENT else FREE
        else:
            subject = req.subject
        try:
            art, seconds = painters[req.model].generate(control, None if subject == FREE else subject, req.style, req.seed)
        except torch.OutOfMemoryError as e:
            art, oom = None, str(e).split(". If reserved")[0]
        if art is None:
            # Outside the except block, so the traceback no longer pins the half-finished tensors.
            torch.cuda.empty_cache()
            print(f"{req.model}: {oom}; cache released", flush=True)
            raise HTTPException(503, "busy")
    return {
        "seconds": round(seconds, 3),
        "image": "data:image/jpeg;base64," + base64.b64encode(jpeg_bytes(art)).decode(),
        "guesses": [{"key": k, "label": LABELS[k], "prob": round(p, 3)} for k, p in guesses],
        "subject": subject,
        "subject_label": LABELS.get(subject, "自由发挥"),
        "model": req.model,
    }
