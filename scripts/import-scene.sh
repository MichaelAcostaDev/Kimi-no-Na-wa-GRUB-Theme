#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/lib/common.sh"
source "${SCRIPT_DIR}/lib/photo-picker.sh"

usage() {
    cat <<'EOF'
Usage: import-scene.sh IMAGE [--scene tokyo|sky|comet] [--crop GRAVITY]
                             [--scrim none|subtle|menu] [--allow-upscale]
                             [--no-preview]

Create local GRUB-sized copies of a still and render static menu previews.
The source image is never modified. The production installer uses the same
Shell-based ImageMagick conversion pipeline.
EOF
}

src=""
scene=""
crop=""
scrim=""
allow_upscale=0
no_preview=0

while (($#)); do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --scene)
            (($# >= 2)) || die "--scene requires tokyo, sky, or comet."
            scene="${2,,}"; shift 2
            ;;
        --crop)
            (($# >= 2)) || die "--crop requires a crop gravity."
            crop="${2,,}"; shift 2
            ;;
        --scrim)
            (($# >= 2)) || die "--scrim requires none, subtle, or menu."
            scrim="${2,,}"; shift 2
            ;;
        --allow-upscale) allow_upscale=1; shift ;;
        --no-preview) no_preview=1; shift ;;
        --*)
            die "Unknown option: $1. Use --help for usage."
            ;;
        *)
            [[ -z "$src" ]] || die "Only one source image may be specified."
            src="$1"; shift
            ;;
    esac
done

[[ -n "$src" ]] || { usage >&2; exit 2; }
src="$(cd "$(dirname "$src")" && pwd)/$(basename "$src")"
[[ -f "$src" ]] || die "Source image not found: ${src}."
bash "${KIMI_PROCESS_SCRIPT}" --check-deps >/dev/null

read_config() {
    local key="$1" default="$2" line value="$2"
    local config="${KIMI_PROJECT_ROOT}/config/image-processing.conf"
    [[ -f "$config" ]] || { printf '%s' "$default"; return; }
    while IFS= read -r line || [[ -n "$line" ]]; do
        [[ "$line" =~ ^[[:space:]]*${key}= ]] || continue
        value="${line#*=}"
        value="${value%%#*}"
        value="${value//[[:space:]]/}"
    done < "$config"
    printf '%s' "$value"
}

crop="${crop:-$(read_config crop center)}"
scrim="${scrim:-$(read_config scrim none)}"
[[ "$crop" =~ ^(center|left|right|top|bottom)$ ]] || die "Invalid crop gravity: ${crop}."
[[ "$scrim" =~ ^(none|subtle|menu)$ ]] || die "Invalid scrim mode: ${scrim}."

identify_command=(identify)
if command -v magick >/dev/null 2>&1; then
    identify_command=(magick identify)
fi
read -r orig_w orig_h orig_fmt < <("${identify_command[@]}" -ping -format '%w %h %m' "$src")
printf '[INFO] Source: %s (%sx%s, %s)\n' "${src##*/}" "$orig_w" "$orig_h" "$orig_fmt"
if ((orig_w < orig_h)); then
    log_warn "Portrait image: landscape GRUB displays will crop most of its height."
fi

stem="${src##*/}"
stem="${stem%.*}"
stem="${stem//[^A-Za-z0-9._-]/-}"
[[ -n "$stem" ]] || stem=background
scene="${scene:-$(photo_guess_preset "$src")}"
case "$scene" in
    tokyo) preset="${KIMI_THEME_SRC_DIR}/presets/tokyo.txt" ;;
    sky|comet) preset="${KIMI_THEME_SRC_DIR}/presets/sky.txt" ;;
    *) die "Unknown scene: ${scene}. Choose tokyo, sky, or comet." ;;
esac

outputs=()
for size in 1280x720 1920x1080 2560x1440; do
    width="${size%x*}"
    height="${size#*x}"
    if ((width == 2560 && orig_w < 2200 && allow_upscale == 0)); then
        log_info "Skipping ${size} (source width ${orig_w}px; pass --allow-upscale to force)."
        continue
    fi
    dest="${KIMI_GENERATED_DIR}/${stem}-${size}.png"
    bash "${KIMI_PROCESS_SCRIPT}" --process "$src" --output "$dest" \
        --width "$width" --height "$height" --crop "$crop" --scrim "$scrim" >/dev/null
    printf '[ OK ] %s (%s, opaque RGB PNG, %s KiB)\n' \
        "${dest#${KIMI_PROJECT_ROOT}/}" "$size" "$(( $(stat -c %s "$dest") / 1024 ))"
    outputs+=("$dest")
done

if ((no_preview == 0)); then
    mkdir -p "${KIMI_PROJECT_ROOT}/previews/local"
    for dest in "${outputs[@]}"; do
        case "${dest##*-}" in
            1920x1080.png) width=1920; height=1080 ;;
            1280x720.png) width=1280; height=720 ;;
            *) continue ;;
        esac
        preview_preset="${scene}"
        [[ "$preview_preset" == "comet" ]] && preview_preset="sky"
        bash "${SCRIPT_DIR}/render-preview.sh" --preset "${preview_preset}" \
            --background "$dest" \
            --output "${KIMI_PROJECT_ROOT}/previews/local/${dest##*/}" \
            --width "$width" --height "$height"
    done
fi

printf '\n[DONE] Original image was not modified.\n'
printf 'Install the selected image from the guided chooser: sudo ./scripts/install.sh\n'
