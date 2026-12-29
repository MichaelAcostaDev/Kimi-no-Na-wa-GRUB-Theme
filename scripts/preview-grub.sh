#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/lib/common.sh"
source "${SCRIPT_DIR}/lib/photo-picker.sh"

usage() {
    cat <<'EOF'
Usage:
  preview-grub.sh [--preset tokyo|sky|fallback] [--background IMAGE]
                  [--resolution WIDTHxHEIGHT] [--output PNG]
                  [--terminal] [--animation GIF]

Boot the actual GRUB theme in QEMU and capture its framebuffer. The optional
terminal output converts that real framebuffer to a color thumbnail. An
animated GIF contains consecutive real GRUB countdown frames.
EOF
}

PRESET=fallback
BACKGROUND=""
RESOLUTION=1280x720
OUTPUT="${TMPDIR:-/tmp}/kimi-grub-preview.png"
TERMINAL=0
ANIMATION=""

while (($#)); do
    case "$1" in
        --help|-h) usage; exit 0 ;;
        --preset) (($# >= 2)) || die "--preset requires a name."; PRESET="$2"; shift 2 ;;
        --background) (($# >= 2)) || die "--background requires an image path."; BACKGROUND="$2"; shift 2 ;;
        --resolution) (($# >= 2)) || die "--resolution requires WIDTHxHEIGHT."; RESOLUTION="$2"; shift 2 ;;
        --output) (($# >= 2)) || die "--output requires a PNG path."; OUTPUT="$2"; shift 2 ;;
        --terminal) TERMINAL=1; shift ;;
        --animation) (($# >= 2)) || die "--animation requires a GIF path."; ANIMATION="$2"; shift 2 ;;
        *) die "Unknown option: $1" ;;
    esac
done

case "$PRESET" in
    tokyo|sky|fallback) PRESET_FILE="${KIMI_THEME_SRC_DIR}/presets/${PRESET}.txt" ;;
    *) die "Unknown preset '${PRESET}'. Choose tokyo, sky, or fallback." ;;
esac

if [[ ! "$RESOLUTION" =~ ^([0-9]{3,4})x([0-9]{3,4})$ ]]; then
    die "Invalid resolution '${RESOLUTION}'. Use WIDTHxHEIGHT, for example 1280x720."
fi
TARGET_WIDTH="${BASH_REMATCH[1]}"
TARGET_HEIGHT="${BASH_REMATCH[2]}"

[[ -f "$PRESET_FILE" ]] || die "Theme preset is missing: ${PRESET_FILE}"
[[ -z "$BACKGROUND" || -f "$BACKGROUND" ]] || die "Background image is missing: ${BACKGROUND}"
[[ "${OUTPUT,,}" == *.png ]] || die "Preview output must use a .png extension."
[[ -z "$ANIMATION" || "${ANIMATION,,}" == *.gif ]] ||
    die "Countdown animation output must use a .gif extension."
if ((TERMINAL)) && [[ ! -t 1 ]]; then
    die "--terminal requires an interactive terminal."
fi

MAGICK_BIN=""
IDENTIFY_COMMAND=()
if command -v magick >/dev/null 2>&1; then
    MAGICK_BIN=magick
    IDENTIFY_COMMAND=(magick identify)
elif command -v convert >/dev/null 2>&1; then
    MAGICK_BIN=convert
    command -v identify >/dev/null 2>&1 && IDENTIFY_COMMAND=(identify)
fi
[[ -n "$MAGICK_BIN" ]] || die "ImageMagick is required to prepare and capture previews."
[[ ${#IDENTIFY_COMMAND[@]} -gt 0 ]] || die "ImageMagick's identify command is required to verify the framebuffer size."

for dependency in grub-mkrescue grub-script-check qemu-system-x86_64 socat; do
    command -v "$dependency" >/dev/null 2>&1 ||
        die "Missing preview dependency '${dependency}'. Install GRUB rescue, QEMU, xorriso, mtools, and socat."
done

if [[ -n "$ANIMATION" ]]; then
    animation_parent="$(dirname "$ANIMATION")"
    mkdir -p "$animation_parent"
    ANIMATION="$(cd "$animation_parent" && pwd)/$(basename "$ANIMATION")"
fi
output_parent="$(dirname "$OUTPUT")"
mkdir -p "$output_parent"
OUTPUT="$(cd "$output_parent" && pwd)/$(basename "$OUTPUT")"

work_dir="$(mktemp -d "${TMPDIR:-/tmp}/kimi-grub-preview.XXXXXX")"
qemu_pid=""
cleanup() {
    if [[ -n "$qemu_pid" ]] && kill -0 "$qemu_pid" 2>/dev/null; then
        kill "$qemu_pid"
        wait "$qemu_pid" 2>/dev/null || true
    fi
    rm -rf -- "$work_dir"
}
trap cleanup EXIT

iso_root="${work_dir}/iso"
theme_root="${iso_root}/boot/grub/themes/kimi-no-na-wa"
mkdir -p "${iso_root}/boot/grub" "${theme_root}/elements" "${theme_root}/icons"
cp "${KIMI_THEME_SRC_DIR}"/*.pf2 "${theme_root}/"
cp "${KIMI_THEME_SRC_DIR}/elements/"*.png "${theme_root}/elements/"
cp "${KIMI_THEME_SRC_DIR}/icons/"*.png "${theme_root}/icons/"
cp "$PRESET_FILE" "${theme_root}/theme.txt"

if [[ -n "$BACKGROUND" ]]; then
    image_options="$(awk -F= '
        /^[[:space:]]*crop[[:space:]]*=/ {
            gsub(/[[:space:]]/, "", $2)
            crop = tolower($2)
        }
        /^[[:space:]]*scrim[[:space:]]*=/ {
            gsub(/[[:space:]]/, "", $2)
            scrim = tolower($2)
        }
        END { printf "%s|%s", crop, scrim }
    ' "${KIMI_PROJECT_ROOT}/config/image-processing.conf")"
    IFS='|' read -r crop_gravity scrim_mode <<<"$image_options"
    [[ -n "$crop_gravity" ]] || crop_gravity=center
    [[ -n "$scrim_mode" ]] || scrim_mode=none
    "${SCRIPT_DIR}/process-background.sh" --process "$BACKGROUND" \
        --output "${theme_root}/background.png" \
        --width "$TARGET_WIDTH" --height "$TARGET_HEIGHT" \
        --crop "$crop_gravity" --scrim "$scrim_mode"
else
    cp "${KIMI_THEME_SRC_DIR}/background.png" "${theme_root}/background.png"
fi

grub_cfg="${iso_root}/boot/grub/grub.cfg"
cat >"$grub_cfg" <<EOF
set timeout=20
set timeout_style=menu
set default=0
insmod all_video
insmod gfxmenu
insmod gfxterm
insmod png
set gfxmode=${RESOLUTION}x32,auto
set gfxpayload=keep
EOF
for font in "${theme_root}/"*.pf2; do
    printf 'loadfont ($root)/boot/grub/themes/kimi-no-na-wa/%s\n' "$(basename "$font")" >>"$grub_cfg"
done
cat >>"$grub_cfg" <<'EOF'
set theme=($root)/boot/grub/themes/kimi-no-na-wa/theme.txt
terminal_output gfxterm
menuentry 'Arch Linux' --class arch {
    echo 'Arch Linux preview entry'
}
menuentry 'Advanced options for Arch Linux' --class submenu {
    echo 'Advanced options preview entry'
}
menuentry 'Windows Boot Manager' --class windows {
    echo 'Windows preview entry'
}
menuentry 'Fedora Linux' --class fedora {
    echo 'Fedora preview entry'
}
menuentry 'Ubuntu Linux' --class ubuntu {
    echo 'Ubuntu preview entry'
}
menuentry 'UEFI Firmware Settings' --class efi {
    echo 'UEFI preview entry'
}
EOF

grub-script-check "$grub_cfg" ||
    die "The generated GRUB preview configuration is invalid."

iso_path="${work_dir}/preview.iso"
monitor_path="${work_dir}/monitor.sock"
qemu_log="${work_dir}/qemu.log"
grub-mkrescue -o "$iso_path" "$iso_root" >"${work_dir}/grub-mkrescue.log" 2>&1 ||
    {
        cat "${work_dir}/grub-mkrescue.log" >&2
        die "Could not build the GRUB preview ISO."
    }

qemu-system-x86_64 \
    -machine accel=tcg -m 256 -cdrom "$iso_path" \
    -display none -monitor "unix:${monitor_path},server=on,wait=off" \
    -serial none -no-reboot >"$qemu_log" 2>&1 &
qemu_pid=$!

for _ in {1..100}; do
    [[ -S "$monitor_path" ]] && break
    if ! kill -0 "$qemu_pid" 2>/dev/null; then
        cat "$qemu_log" >&2
        die "QEMU exited before its monitor became ready."
    fi
    sleep 0.1
done
[[ -S "$monitor_path" ]] || die "Timed out waiting for the QEMU monitor."

sleep 4

capture_frame() {
    local destination="$1"
    printf 'screendump %s\n' "$destination" |
        socat - "UNIX-CONNECT:${monitor_path}" >/dev/null
    [[ -s "$destination" ]] || die "GRUB did not produce a framebuffer capture."
}

first_frame="${work_dir}/frame-00.ppm"
capture_frame "$first_frame"
"$MAGICK_BIN" "$first_frame" "$OUTPUT" ||
    die "Could not convert the GRUB framebuffer to ${OUTPUT}."

actual_resolution="$("${IDENTIFY_COMMAND[@]}" -format '%wx%h' "$OUTPUT" 2>/dev/null)"
[[ "$actual_resolution" == "$RESOLUTION" ]] ||
    die "GRUB rendered at ${actual_resolution}, not the requested ${RESOLUTION}; preview is not an exact-size match."

if [[ -n "$ANIMATION" ]]; then
    frame_paths=("$first_frame")
    for frame in {1..7}; do
        sleep 1
        frame_path="${work_dir}/frame-$(printf '%02d' "$frame").ppm"
        capture_frame "$frame_path"
        frame_paths+=("$frame_path")
    done
    "$MAGICK_BIN" -delay 100 "${frame_paths[@]}" -loop 0 "$ANIMATION" ||
        die "Could not create countdown animation ${ANIMATION}."
fi

printf 'Actual GRUB preview saved to %s\n' "$OUTPUT"
if [[ -n "$ANIMATION" ]]; then
    printf 'Real GRUB countdown frames saved to %s\n' "$ANIMATION"
fi
if ((TERMINAL)); then
    photo_show_thumbnail "$OUTPUT" "$MAGICK_BIN"
fi
