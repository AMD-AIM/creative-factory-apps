#!/bin/sh
# Container entry point: download the pinned models (through HF_ENDPOINT), then serve offline on $PORT.
set -e
cd "$(dirname "$0")"
python3 download_models.py
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
exec python3 -m uvicorn server:app --host 0.0.0.0 --port "${PORT:-7860}" --no-access-log
