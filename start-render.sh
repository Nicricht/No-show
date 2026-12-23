#!/usr/bin/env bash
set -euo pipefail
export NOSHOW_DB="${NOSHOW_DB:-$PWD/data/no_show.sqlite3}"
mkdir -p "$(dirname "$NOSHOW_DB")"
python -m app.import_data demo-data.zip
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
