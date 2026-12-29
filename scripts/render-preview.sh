#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/lib/common.sh"

usage() {
    cat <<'EOF'
Usage:
  render-preview.sh [--preset tokyo|sky|fallback]
                    [--background IMAGE] [--output PNG]
                    [--resolution WIDTHxHEIGHT]
                    [--animation GIF] [--terminal]

Generate a public or local preview from the real GRUB framebuffer in QEMU.
EOF
}

PRESET="fallback"
BACKGROUND=""
OUTPUT="${KIMI_PROJECT_ROOT}/previews/preview.png"
RESOLUTION="1280x720"
ANIMATION=""
TERMINAL=0

while (($#)); do
    case "$1" in
        --preset) (($# >= 2)) || die "--preset requires a name."; PRESET="$2"; shift 2 ;;
        --background) (($# >= 2)) || die "--background requires an image."; BACKGROUND="$2"; shift 2 ;;
        --output) (($# >= 2)) || die "--output requires a PNG path."; OUTPUT="$2"; shift 2 ;;
        --resolution|--width) (($# >= 2)) || die "${1} requires a value.";
            if [[ "$1" == "--width" ]]; then RESOLUTION="${2}x720"; else RESOLUTION="$2"; fi
            shift 2 ;;
        --height) (($# >= 2)) || die "--height requires a value.";
            RESOLUTION="${RESOLUTION%x*}x${2}"; shift 2 ;;
        --animation) (($# >= 2)) || die "--animation requires a GIF."; ANIMATION="$2"; shift 2 ;;
        --terminal) TERMINAL=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "Unknown option: $1" ;;
    esac
done

args=(--preset "$PRESET" --resolution "$RESOLUTION" --output "$OUTPUT")
[[ -z "$BACKGROUND" ]] || args+=(--background "$BACKGROUND")
[[ -z "$ANIMATION" ]] || args+=(--animation "$ANIMATION")
((TERMINAL)) && args+=(--terminal)

bash "${KIMI_SCRIPTS_DIR}/preview-grub.sh" "${args[@]}"
