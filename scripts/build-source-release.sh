#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
OUTPUT_DIR=${1:-"$PROJECT_ROOT/dist"}
mkdir -p "$OUTPUT_DIR"
OUTPUT_DIR=$(cd -- "$OUTPUT_DIR" && pwd)
PACKAGE_NAME=COMPTA-PRO-MAROC-source
ARCHIVE="$OUTPUT_DIR/$PACKAGE_NAME.tar.gz"
CHECKSUM="$ARCHIVE.sha256"
STAGING_ROOT=$(mktemp -d)
TEMP_ARCHIVE="$OUTPUT_DIR/.$PACKAGE_NAME.$$.tmp.tar.gz"
TEMP_CHECKSUM="$OUTPUT_DIR/.$PACKAGE_NAME.$$.tmp.sha256"
trap 'rm -rf "$STAGING_ROOT"; rm -f "$TEMP_ARCHIVE" "$TEMP_CHECKSUM"' EXIT

PACKAGE_ROOT="$STAGING_ROOT/COMPTA-PRO-MAROC"
mkdir -p "$PACKAGE_ROOT/database"
cp -a "$PROJECT_ROOT/app" "$PACKAGE_ROOT/"
cp -a "$PROJECT_ROOT/docs" "$PACKAGE_ROOT/"
cp -a "$PROJECT_ROOT/tests" "$PACKAGE_ROOT/"
cp -a "$PROJECT_ROOT/scripts" "$PACKAGE_ROOT/"
cp -a "$PROJECT_ROOT/.github" "$PACKAGE_ROOT/"
cp -a "$PROJECT_ROOT/LICENSE" "$PROJECT_ROOT/CONTRIBUTING.md" \
    "$PROJECT_ROOT/SECURITY.md" "$PROJECT_ROOT/CHANGELOG.md" "$PACKAGE_ROOT/"
cp -a "$PROJECT_ROOT/README.md" "$PROJECT_ROOT/.gitignore" \
    "$PROJECT_ROOT/pytest.ini" "$PROJECT_ROOT/requirements.txt" \
    "$PROJECT_ROOT/requirements.lock" "$PROJECT_ROOT/requirements-dev.txt" "$PACKAGE_ROOT/"
cp -a "$PROJECT_ROOT/database/schema.sql" "$PACKAGE_ROOT/database/"

find "$PACKAGE_ROOT" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$PACKAGE_ROOT" -type f -name '*.py[co]' -delete
tar -czf "$TEMP_ARCHIVE" -C "$STAGING_ROOT" COMPTA-PRO-MAROC
gzip -t "$TEMP_ARCHIVE"

ARCHIVE_LIST=$(tar -tzf "$TEMP_ARCHIVE")
for required in \
    COMPTA-PRO-MAROC/README.md \
    COMPTA-PRO-MAROC/LICENSE \
    COMPTA-PRO-MAROC/CONTRIBUTING.md \
    COMPTA-PRO-MAROC/SECURITY.md \
    COMPTA-PRO-MAROC/.github/workflows/linux.yml \
    COMPTA-PRO-MAROC/app/main.py \
    COMPTA-PRO-MAROC/database/schema.sql \
    COMPTA-PRO-MAROC/docs/installation-linux.md \
    COMPTA-PRO-MAROC/docs/installation-mx-linux.md \
    COMPTA-PRO-MAROC/tests/test_stability_security.py; do
    if ! grep -Fxq "$required" <<<"$ARCHIVE_LIST"; then
        echo "Élément obligatoire absent du paquet : $required" >&2
        exit 1
    fi
done

if grep -Eq '(^|/)(\.session_secret|\.env|[^/]*\.sqlite3(-wal|-shm)?|\.venv|\.git)(/|$)' <<<"$ARCHIVE_LIST"; then
    echo "Le paquet contient un fichier local ou sensible; diffusion annulée." >&2
    exit 1
fi

mv -f "$TEMP_ARCHIVE" "$ARCHIVE"
sha256sum "$ARCHIVE" | awk -v name="$(basename -- "$ARCHIVE")" '{print $1 "  " name}' > "$TEMP_CHECKSUM"
mv -f "$TEMP_CHECKSUM" "$CHECKSUM"
printf 'Paquet source créé : %s\n' "$ARCHIVE"
printf 'Empreinte SHA-256 : %s\n' "$CHECKSUM"
