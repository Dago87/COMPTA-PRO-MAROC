#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
START_SCRIPT="$PROJECT_ROOT/scripts/run-local.sh"
SYSTEMCTL_BIN=${SYSTEMCTL_BIN:-systemctl}
UNIT_NAME=compta-pro-maroc.service
CONFIG_HOME=${XDG_CONFIG_HOME:-"$HOME/.config"}
UNIT_DIR="$CONFIG_HOME/systemd/user"

if [[ ! -x "$PROJECT_ROOT/.venv/bin/uvicorn" || ! -x "$START_SCRIPT" ]]; then
	echo "Python environment missing. Run scripts/install-linux.sh first." >&2
    exit 1
fi
if [[ "$PROJECT_ROOT" =~ [[:space:]] ]]; then
    echo "Le dossier du projet ne doit pas contenir d’espace pour ce service systemd." >&2
    exit 1
fi
if ! command -v "$SYSTEMCTL_BIN" >/dev/null 2>&1; then
	echo "systemctl was not found; this system may use another init system." >&2
    exit 1
fi
if ! "$SYSTEMCTL_BIN" --user show-environment >/dev/null 2>&1; then
    echo "Le gestionnaire systemd utilisateur n’est pas disponible pour cette session." >&2
    exit 1
fi

escape_unit_value() {
    local value=${1//\\/\\\\}
    value=${value//\"/\\\"}
    printf '"%s"' "$value"
}

mkdir -p "$UNIT_DIR"
temporary_unit=$(mktemp "$UNIT_DIR/.compta-pro-maroc.XXXXXX")
trap 'rm -f "$temporary_unit"' EXIT
{
    printf '[Unit]\nDescription=COMPTA PRO MAROC (application locale)\nAfter=default.target\n\n'
    printf '[Service]\nType=simple\n'
    printf 'WorkingDirectory=%s\n' "$PROJECT_ROOT"
    printf 'ExecStart=%s\n' "$(escape_unit_value "$START_SCRIPT")"
    printf 'Restart=on-failure\nRestartSec=5s\nUMask=0077\nNoNewPrivileges=yes\nPrivateTmp=yes\n\n'
    printf '[Install]\nWantedBy=default.target\n'
} > "$temporary_unit"
chmod 644 "$temporary_unit"
mv -f "$temporary_unit" "$UNIT_DIR/$UNIT_NAME"
trap - EXIT

"$SYSTEMCTL_BIN" --user daemon-reload
"$SYSTEMCTL_BIN" --user enable --now "$UNIT_NAME"
printf 'Service utilisateur installé : %s\n' "$UNIT_NAME"
printf 'État : %s --user status %s\n' "$SYSTEMCTL_BIN" "$UNIT_NAME"
