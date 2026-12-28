#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ -x ".venv/bin/python" ]]; then
  exec ".venv/bin/python" -m manim_studio.app "$@"
else
  echo "Ambiente virtuale .venv non trovato in $SCRIPT_DIR" >&2
  echo "Esegui: uv venv --python 3.12 && uv pip install -e '.[dev]'" >&2
  exit 1
fi
