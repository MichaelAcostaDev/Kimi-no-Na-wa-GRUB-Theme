#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/lib/common.sh"

usage() {
    cat <<'EOF'
Usage: build-assets.sh [--check]

Validates and reports the checked-in GRUB assets. The repository ships all
runtime UI assets directly; no external asset-generation runtime is required.
EOF
}

CHECK=0
while (($#)); do
    case "$1" in
        --check) CHECK=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown option: $1" ;;
    esac
done

required=(
    "$KIMI_THEME_SRC_DIR/theme.txt"
    "$KIMI_THEME_SRC_DIR/background.png"
    "$KIMI_THEME_SRC_DIR/elements/header.png"
)
for file in "${required[@]}"; do
    [[ -f "$file" ]] || die "Missing required theme asset: ${file#${KIMI_PROJECT_ROOT}/}"
done

fonts=("$KIMI_THEME_SRC_DIR"/*.pf2)
((${#fonts[@]} > 0)) || die "No PFF2 fonts found."
for font in "${fonts[@]}"; do
    [[ -s "$font" ]] || die "Empty PFF2 font: ${font#${KIMI_PROJECT_ROOT}/}"
done

for pattern in 'elements/menu_*.png' 'elements/select_*.png' 'elements/progress_bar_*.png' 'elements/progress_hl_*.png'; do
    for file in "$KIMI_THEME_SRC_DIR"/$pattern; do
        [[ -f "$file" ]] || die "Missing asset matching ${pattern}."
    done
done

if [[ -n "$(find "$KIMI_THEME_SRC_DIR" -type l -print -quit)" ]]; then
    die "Symlinks are not allowed in theme/."
fi

printf 'Shell asset validation passed: %d PFF2 fonts, runtime PNG assets present.\n' "$((${#fonts[@]}))"
