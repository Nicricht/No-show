#!/usr/bin/env bash
set -euo pipefail
export NOSHOW_DB="${NOSHOW_DB:-$PWD/data/demo-seed.sqlite3}"
export NOSHOW_ISOLATED_DEMO=1
if [[ "${RENDER:-}" == "true" ]]; then export NOSHOW_SECURE_COOKIE=1; fi
mkdir -p "$(dirname "$NOSHOW_DB")"
python -m app.import_data demo-data.zip
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
