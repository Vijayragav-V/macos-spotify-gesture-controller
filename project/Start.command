#!/bin/zsh
set -e
cd "${0:A:h}"
envdir="$PWD/.venv"
if [[ ! -f "$envdir/.hand-preview-ready" ]]; then
  /usr/bin/python3 -m venv "$envdir"
  "$envdir/bin/python" -m pip install --upgrade pip
  "$envdir/bin/python" -m pip install -r requirements.txt
  touch "$envdir/.hand-preview-ready"
fi
./build-overlay.sh || echo "Continuing without the notch overlay." >&2
export MPLCONFIGDIR="$envdir/matplotlib"
exec "$envdir/bin/python" preview.py "$@"
