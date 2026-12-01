#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
UVICORN="$PROJECT_ROOT/.venv/bin/uvicorn"

if [ ! -x "$UVICORN" ]; then
    echo "Python environment missing. Run scripts/install-linux.sh first." >&2
    exit 1
fi

cd "$PROJECT_ROOT"
exec "$UVICORN" app.main:app --host 127.0.0.1 --port "${COMPTA_PORT:-8000}" --workers 1
