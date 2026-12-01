#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHON_BIN=${PYTHON_BIN:-python3}
VENV="$PROJECT_ROOT/.venv"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "Python 3.10 or newer is required. Install Python and the venv package, then retry." >&2
    echo "Set PYTHON_BIN to select a specific interpreter." >&2
    exit 1
fi

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "Python 3.10 or newer is required (set PYTHON_BIN to select another interpreter)." >&2
    exit 1
fi
PYTHON_VERSION=$("$PYTHON_BIN" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')

if [ ! -x "$VENV/bin/python" ]; then
    "$PYTHON_BIN" -m venv "$VENV"
fi

if ! "$VENV/bin/python" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "The existing .venv uses Python older than 3.10. Remove only .venv and retry." >&2
    exit 1
fi
VENV_PYTHON_VERSION=$("$VENV/bin/python" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
if [ "$VENV_PYTHON_VERSION" != "$PYTHON_VERSION" ]; then
    echo "The existing .venv uses Python $VENV_PYTHON_VERSION, but $PYTHON_BIN is Python $PYTHON_VERSION." >&2
    echo "Remove only .venv to switch Python versions, then retry." >&2
    exit 1
fi

if [ -n "${COMPTA_WHEELHOUSE:-}" ]; then
    if [ ! -d "$COMPTA_WHEELHOUSE" ]; then
        echo "Wheelhouse not found: $COMPTA_WHEELHOUSE" >&2
        exit 1
    fi
    "$VENV/bin/python" -m pip install --no-index --find-links "$COMPTA_WHEELHOUSE" -r "$PROJECT_ROOT/requirements.lock"
else
    "$VENV/bin/python" -m pip install -r "$PROJECT_ROOT/requirements.lock"
fi

"$VENV/bin/python" -m pip check
mkdir -p "$PROJECT_ROOT/database"
chmod 700 "$PROJECT_ROOT/database"
echo "Installation complete. Run scripts/run-local.sh to start the application."
