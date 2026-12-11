#!/bin/sh
# Container entry point: download the pinned models (needs HF_ENDPOINT), then serve offline on $PORT.
set -e
cd "$(dirname "$0")"
mkdir -p "$HF_HOME" "$TORCH_HOME" "$XDG_CACHE_HOME" "$MIOPEN_USER_DB_PATH"
python3 download_models.py
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
exec python3 -m uvicorn server:app --host 0.0.0.0 --port "${PORT:-7860}" --no-access-log