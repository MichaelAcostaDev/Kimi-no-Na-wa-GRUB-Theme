#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/lib/common.sh"
source "${SCRIPT_DIR}/lib/photo-picker.sh"

IMAGE_COMMAND=()
IDENTIFY_COMMAND=()

usage() {
    cat <<'EOF'
Usage:
  process-background.sh --check-deps [--distro-id ID]
  process-background.sh --list [--library DIR]
  process-background.sh --list0 [--library DIR]
  process-background.sh --process IMAGE --output PNG [--width PX --height PX]
                         [--crop center|left|right|top|bottom]
                         [--scrim none|subtle|menu]

Discovers and cover-crops stills using ImageMagick. Original images are never changed.
EOF
}

find_magick() {
    if command -v magick >/dev/null 2>&1; then
        IMAGE_COMMAND=(magick)
        IDENTIFY_COMMAND=(magick identify)
        return 0
    fi
    if command -v convert >/dev/null 2>&1 && command -v identify >/dev/null 2>&1; then
        IMAGE_COMMAND=(convert)
        IDENTIFY_COMMAND=(identify)
        return 0
    fi
    return 1
}

list_images() {
    local library="$1"
    local format="$2"
    local index=0 file name scene meta dimensions
    local -a files=()

    if [[ -d "$library" ]]; then
        mapfile -d '' -t files < <(
            find "$library" -maxdepth 1 -type f \
                \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' \) \
                ! -name '.*' -print0 | sort -z
        )
    fi

    for file in "${files[@]}"; do
        index=$((index + 1))
        name="${file##*/}"
        scene="$(photo_guess_preset "$name")"
        if ((${#IDENTIFY_COMMAND[@]})) &&
           dimensions="$("${IDENTIFY_COMMAND[@]}" -ping -format '%w×%h %m' "$file" 2>/dev/null)"; then
            meta="$dimensions"
        elif ((${#IDENTIFY_COMMAND[@]})); then
            meta="unreadable: ImageMagick could not read this image"
        else
            meta="image dimensions unavailable"
        fi

        if [[ "$format" == "nul" ]]; then
            printf '%s\0%s\0%s\0%s\0' "$file" "$name" "$scene" "$meta"
        else
            printf '%d) %-42s %s\n' "$index" "$name" "$meta"
        fi
    done
}

process_image() {
    local src="$1" dest="$2" width="$3" height="$4" crop="$5" scrim="$6"
    local gravity
    local -a command=("${IMAGE_COMMAND[@]}" "$src" -auto-orient)

    [[ -f "$src" ]] || die "Source image not found: ${src}."
    [[ "$width" =~ ^[1-9][0-9]*$ && "$height" =~ ^[1-9][0-9]*$ ]] || die "Image width and height must be positive integers."

    case "$crop" in
        center) gravity=center ;;
        left) gravity=west ;;
        right) gravity=east ;;
        top) gravity=north ;;
        bottom) gravity=south ;;
        *) die "Unknown crop '${crop}'. Choose center, left, right, top, or bottom." ;;
    esac
    case "$scrim" in
        none|subtle|menu) ;;
        *) die "Unknown scrim '${scrim}'. Choose none, subtle, or menu." ;;
    esac

    mkdir -p "$(dirname "$dest")"
    command+=(-gravity "$gravity" -resize "${width}x${height}^" -extent "${width}x${height}")
    if [[ "$scrim" != "none" ]]; then
        local alpha=0.22
        [[ "$scrim" == "menu" ]] && alpha=0.34
        local band_width=$((width * 42 / 100))
        command+=(
            "(" -size "${height}x${band_width}"
            "gradient:rgba(5,8,22,${alpha})-rgba(5,8,22,0)"
            -rotate 90 ")"
            -gravity west -compose over -composite
        )
    fi
    command+=(-strip -alpha off -colorspace sRGB "PNG24:${dest}")
    "${command[@]}"

    [[ -s "$dest" ]] || die "ImageMagick produced no image at ${dest}."
    local color_type
    color_type="$(od -An -tu1 -j25 -N1 "$dest" | tr -d '[:space:]')"
    [[ "$color_type" == "2" ]] || die "Converted image is not an opaque RGB PNG."
    printf '%s\n' "$dest"
}

ACTION=""
LIBRARY="${KIMI_LIBRARY_DIR:-${KIMI_PROJECT_ROOT}/theme/elements/Themes}"
SRC=""
DEST=""
WIDTH=1920
HEIGHT=1080
CROP=center
SCRIM=none
DISTRO_ID=""

while (($#)); do
    case "$1" in
        --help|-h) usage; exit 0 ;;
        --check-deps) ACTION=check-deps; shift ;;
        --list) ACTION=list; shift ;;
        --list0) ACTION=list0; shift ;;
        --process) ACTION=process; (($# >= 2)) || die "--process requires an image path."; SRC="$2"; shift 2 ;;
        --library) (($# >= 2)) || die "--library requires a directory."; LIBRARY="$2"; shift 2 ;;
        --output) (($# >= 2)) || die "--output requires a PNG path."; DEST="$2"; shift 2 ;;
        --width) (($# >= 2)) || die "--width requires a pixel count."; WIDTH="$2"; shift 2 ;;
        --height) (($# >= 2)) || die "--height requires a pixel count."; HEIGHT="$2"; shift 2 ;;
        --crop) (($# >= 2)) || die "--crop requires a gravity."; CROP="$2"; shift 2 ;;
        --scrim) (($# >= 2)) || die "--scrim requires a mode."; SCRIM="$2"; shift 2 ;;
        --distro-id) (($# >= 2)) || die "--distro-id requires a distribution ID."; DISTRO_ID="$2"; shift 2 ;;
        *) die "Unknown option: $1. Use --help for usage." ;;
    esac
done

if ! find_magick && [[ "$ACTION" == "process" || "$ACTION" == "check-deps" ]]; then
    if [[ "$ACTION" == "check-deps" ]]; then
        log_error "ImageMagick (magick or convert + identify) is required."
        case "${DISTRO_ID,,}" in
            arch|manjaro|endeavouros|cachyos) printf 'Install with: sudo pacman -S imagemagick\n' >&2 ;;
            fedora|rhel|centos|rocky|almalinux) printf 'Install with: sudo dnf install ImageMagick\n' >&2 ;;
            *) printf 'Install with: sudo apt install imagemagick\n' >&2 ;;
        esac
        exit 1
    fi
    die "ImageMagick is required for image discovery and conversion."
fi

case "$ACTION" in
    check-deps) printf '%s\n' "ImageMagick is ready." ;;
    list) list_images "$LIBRARY" text ;;
    list0) list_images "$LIBRARY" nul ;;
    process)
        [[ -n "$DEST" ]] || die "--process requires --output."
        process_image "$SRC" "$DEST" "$WIDTH" "$HEIGHT" "$CROP" "$SCRIM"
        ;;
    *) usage >&2; exit 2 ;;
esac
