"""Download the pinned model weights into MODELS_DIR (default /models) before the server starts.

Skips when MODELS_DIR/.complete records the same pins; exits non-zero after retries fail.
huggingface_hub reads HF_ENDPOINT, so no download host is written here.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

MODELS = Path(os.environ.get("MODELS_DIR", "/models"))
MARKER = MODELS / ".complete"

# (Hugging Face repo, full 40-character commit, keyword arguments for snapshot_download).
# List only the files the app loads in allow_patterns.
DOWNLOADS = [
    # ("<org>/<model>", "<40-character commit>",
    #  dict(local_dir=MODELS / "<model>", allow_patterns=["config.json", "*.safetensors"])),
]
# What .complete records: a changed commit or file list downloads again.
PINS = {repo: [revision, kw.get("allow_patterns")] for repo, revision, kw in DOWNLOADS}


def fetch(repo, revision, kw):
    from huggingface_hub import snapshot_download

    for attempt in range(1, 6):
        try:
            snapshot_download(repo_id=repo, revision=revision, **kw)
            return
        except Exception as e:  # noqa: BLE001 -- retry any network error; downloads resume
            print(f"{repo}: attempt {attempt} failed: {e}", flush=True)
            time.sleep(10 * attempt)
    sys.exit(f"{repo}@{revision}: download failed after 5 attempts")


for repo, revision, _ in DOWNLOADS:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        sys.exit(f"{repo}: pin a full 40-character commit, not {revision!r}")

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
