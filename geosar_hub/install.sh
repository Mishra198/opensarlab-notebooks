#!/usr/bin/env bash
# One-time setup: creates a virtual environment and installs GeoSAR Hub.
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
echo
echo "Done. Start the server with:  ./run.sh"
