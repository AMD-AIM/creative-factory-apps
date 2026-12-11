#!/bin/bash
# Start the doodle booth from this directory. Models and the Python env live beside this script.
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"

export HF_HOME="$ROOT/cache/hf" \
  MODELS_DIR="$ROOT/models" \
  PIP_CACHE_DIR="$ROOT/cache/pip" \
  UV_CACHE_DIR="$ROOT/cache/uv" \
  LLAMA_CACHE="$ROOT/cache/llama" \
  TMPDIR="$ROOT/cache/tmp" \
  XDG_CACHE_HOME="$ROOT/cache/xdg" \
  TORCH_HOME="$ROOT/cache/torch" \
  MIOPEN_USER_DB_PATH="$ROOT/cache/miopen" \
  MIOPEN_CUSTOM_CACHE_DIR="$ROOT/cache/miopen" \
  HF_HUB_OFFLINE=1 \
  TRANSFORMERS_OFFLINE=1 \
  PYTHONUNBUFFERED=1
mkdir -p "$HF_HOME" "$PIP_CACHE_DIR" "$UV_CACHE_DIR" "$LLAMA_CACHE" "$TMPDIR" "$XDG_CACHE_HOME" "$TORCH_HOME" "$MIOPEN_USER_DB_PATH"

# Pick the card with HIP_VISIBLE_DEVICES; 0 by default.
export HIP_VISIBLE_DEVICES="${HIP_VISIBLE_DEVICES:-0}"
export DOODLE_GPU="${DOODLE_GPU:-0}"
unset HSA_VISIBLE_DEVICES
if [ -d /opt/rocm/lib ]; then
  export LD_LIBRARY_PATH="/opt/rocm/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi

exec "$ROOT/.venv/bin/python" -m uvicorn server:app --host "${HOST:-0.0.0.0}" --port "${PORT:-7860}"
