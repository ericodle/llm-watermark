#!/bin/sh
# Checks text for LLM watermarks. The first run installs PyTorch into .venv (several GB).
set -e
dir=$(cd "$(dirname "$0")" && pwd)
if [ ! -f "$dir/.venv/ready" ]; then
    echo "First run: installing PyTorch and Transformers. This happens once." >&2
    python3 -m venv "$dir/.venv"
    "$dir/.venv/bin/pip" install -q -r "$dir/requirements.txt" >&2
    touch "$dir/.venv/ready"
fi
exec "$dir/.venv/bin/python" "$dir/check.py" "$@"
