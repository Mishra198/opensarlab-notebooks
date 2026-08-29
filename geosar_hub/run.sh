#!/usr/bin/env bash
# Start GeoSAR Hub on http://127.0.0.1:8000
set -e
cd "$(dirname "$0")"
PY=.venv/bin/python
[ -x "$PY" ] || PY=python3
exec "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port "${GEOSAR_PORT:-8000}"
