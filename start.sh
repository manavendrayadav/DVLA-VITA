#!/usr/bin/env bash
# Start VITA. Creates .env and the Python environment the first time, and rebuilds the web app when it changed.
set -eu
cd "$(dirname "$0")"

stop() { echo "$1" >&2; exit 1; }

if [ ! -f .env ]; then
    cp .env.example .env
    stop "Created .env. Add a model API key to it, then run this again."
fi
if [ ! -d .venv ]; then
    command -v python3 >/dev/null || stop "Install Python 3.12 first."
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || stop "VITA needs Python 3.12 or newer."
    python3 -m venv .venv
fi
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt

built=web/dist/index.html
if [ ! -f "$built" ] || [ -n "$(find web/src web/public web/index.html web/package-lock.json -newer "$built")" ]; then
    command -v npm >/dev/null || stop "Install Node 24 first."
    (cd web && npm ci && npm run build)
fi
exec .venv/bin/python -m vita
