#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHON_BIN=${PYTHON_BIN:-$PROJECT_ROOT/.venv/bin/python}

if [ ! -x "$PYTHON_BIN" ]; then
	echo "Python environment missing. Run scripts/install-linux.sh and install requirements-dev.txt." >&2
    exit 1
fi

cd "$PROJECT_ROOT"
export PYTHONDONTWRITEBYTECODE=1
"$PYTHON_BIN" -m pip check
"$PYTHON_BIN" -m compileall -q app tests
"$PYTHON_BIN" -m pytest -q
