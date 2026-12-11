"""Download the pinned weights into MODELS_DIR (default /models) before the server starts.

Skips when MODELS_DIR/.complete records the same commits; exits non-zero after retries fail.
huggingface_hub reads HF_ENDPOINT, so no host is named here. Only the files the demo loads are downloaded.
"""

import json
import os
import sys
import time
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

MODELS = Path(os.environ.get("MODELS_DIR", "/models"))
MARKER = MODELS / ".complete"
SDXL_BASE_FILES = [
    "model_index.json",
    "scheduler/*",
    "text_encoder/config.json",
    "text_encoder/model.fp16.safetensors",
    "text_encoder_2/config.json",
    "text_encoder_2/model.fp16.safetensors",
    "tokenizer/*",
    "tokenizer_2/*",
    "unet/config.json",
    "vae/config.json",
]
DOWNLOADS = [
    ("ByteDance/SDXL-Lightning", "c9a24f48e1c025556787b0c58dd67a091ece2e44",
     dict(filename="sdxl_lightning_4step_unet.safetensors", local_dir=MODELS)),
    ("xinsir/controlnet-scribble-sdxl-1.0", "0bed4973b80c2329f76e0abf4196c51dfbf9108c",
     dict(local_dir=MODELS / "controlnet-scribble-sdxl",
          allow_patterns=["config.json", "diffusion_pytorch_model.safetensors"])),
    ("madebyollin/sdxl-vae-fp16-fix", "207b116dae70ace3637169f1ddd2434b91b3a8cd",
     dict(local_dir=MODELS / "sdxl-vae-fp16-fix",
          allow_patterns=["config.json", "diffusion_pytorch_model.safetensors"])),
    ("openai/clip-vit-large-patch14", "32bd64288804d66eefd0ccbe215aa642df71cc41",
     dict(local_dir=MODELS / "clip-vit-large-patch14", allow_patterns=["*.json", "*.txt", "model.safetensors"])),
    ("stabilityai/stable-diffusion-xl-base-1.0", "462165984030d82259a11f4367a4eed129e94a7b",
     dict(local_dir=MODELS / "sdxl-base", allow_patterns=SDXL_BASE_FILES)),
]
# FLUX.2 [klein] 4B (DOODLE_KLEIN=1, the default): about 16 GB more.
if os.environ.get("DOODLE_KLEIN", "1") == "1":
    DOWNLOADS += [
        ("black-forest-labs/FLUX.2-klein-4B", "e7b7dc27f91deacad38e78976d1f2b499d76a294",
         dict(local_dir=MODELS / "flux2-klein-4b",
              allow_patterns=["model_index.json", "scheduler/*", "text_encoder/*", "tokenizer/*", "transformer/*",
                              "vae/*"])),
    ]
# What .complete records: a changed commit or file list downloads again.
PINS = {repo: [revision, kw.get("allow_patterns") or kw.get("filename")] for repo, revision, kw in DOWNLOADS}


def fetch(repo, revision, kw):
    download = hf_hub_download if "filename" in kw else snapshot_download
    for attempt in range(1, 6):
        try:
            download(repo_id=repo, revision=revision, **kw)
            return
        except Exception as e:  # noqa: BLE001 -- retry any network error; downloads resume
            print(f"{repo}: attempt {attempt} failed: {e}", flush=True)
            time.sleep(10 * attempt)
    sys.exit(f"{repo}@{revision}: download failed after 5 attempts")


if MARKER.exists() and json.loads(MARKER.read_text()) == PINS:
    print(f"models in {MODELS} match the pinned commits; skipping download", flush=True)
else:
    MODELS.mkdir(parents=True, exist_ok=True)
    MARKER.unlink(missing_ok=True)
    for repo, revision, kw in DOWNLOADS:
        print(f"downloading {repo}@{revision[:12]}", flush=True)
        fetch(repo, revision, kw)
    MARKER.write_text(json.dumps(PINS, indent=1))
    print(f"models ready in {MODELS}", flush=True)
