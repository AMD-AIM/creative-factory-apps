"""Minimal Creative Factory app: one page, one JSON API and a health check, served on port 7860."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).parent

# The Content-Security-Policy that Creative Factory's entry adds to every response (see docs/runtime-contract.md).
CF_CSP = (
    "sandbox allow-scripts allow-forms; default-src 'self'; img-src 'self' data: blob:; "
    "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; "
    "frame-src 'none'; form-action 'self'"
)

state = {}


@asynccontextmanager
async def lifespan(app):
    # Load models from MODELS_DIR and run one warm-up request here: uvicorn answers nothing,
    # /health included, until this reaches `yield`.
    state.update(greeting="你好")
    print("ready", flush=True)
    yield


app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

if os.environ.get("APP_DEV_CSP") == "1":
    # Local self-test under Creative Factory's headers. The sandboxed page has an opaque origin, so its fetches are CORS.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def cf_csp(request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CF_CSP
        return response


class EchoRequest(BaseModel):
    text: str = Field(min_length=1, max_length=200)


@app.get("/", response_class=HTMLResponse)
def index():
    return (ROOT / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/echo")
def echo(req: EchoRequest):
    return {"reply": f"{state['greeting']}，{req.text}"}
