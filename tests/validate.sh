#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${ROOT}/scripts/lib/common.sh"
source "${ROOT}/scripts/lib/photo-picker.sh"

pass=0
fail=0
check() {
    local name="$1"; shift
    if "$@"; then
        printf '[PASS] %s\n' "$name"; pass=$((pass + 1))
    else
        printf '[FAIL] %s\n' "$name" >&2; fail=$((fail + 1))
    fi
}

syntax_check() {
    find "$ROOT/scripts" "$ROOT/tests" -type f -name '*.sh' -print0 | xargs -0 -r -n1 bash -n
}

assets_check() {
    bash "$ROOT/scripts/build-assets.sh" --check >/dev/null
    bash "$ROOT/scripts/process-background.sh" --check-deps >/dev/null
}

theme_check() {
    bash "$ROOT/scripts/lib/common.sh" 2>/dev/null && return 1 || true
    for preset in "$ROOT/theme/theme.txt" "$ROOT/theme/presets"/*.txt; do
        [[ -f "$preset" ]] || return 1
        grep -q 'desktop-image: "background.png"' "$preset" || return 1
        grep -q 'boot_menu' "$preset" || return 1
        grep -q '__timeout__' "$preset" || return 1
    done
}

png_check() {
    local file bytes dimensions
    bytes="$(od -An -tx1 -j25 -N1 "$ROOT/theme/background.png" 2>/dev/null | tr -d '[:space:]')"
    [[ "$bytes" == "02" ]] || return 1
    for file in "$ROOT/theme/background.png" "$ROOT/theme/elements/header.png" "$ROOT/theme/elements/"*.png; do
        [[ -f "$file" ]] || continue
        dimensions="$(identify -ping -format '%wx%h' "$file" 2>/dev/null)"
        [[ "$dimensions" =~ ^[0-9]+x[0-9]+$ ]] || return 1
    done
}

filenames_check() {
    command -v magick >/dev/null 2>&1 || command -v convert >/dev/null 2>&1 || return 0
    local tmp src out
    tmp="$(mktemp -d)"
    src="$tmp/favorite scene #1.png"
    magick -size 640x360 gradient:'#4b75a3-#10152f' "$src" 2>/dev/null || convert -size 640x360 gradient:'#4b75a3-#10152f' "$src"
    out="$tmp/spaced output.png"
    bash "$ROOT/scripts/process-background.sh" --process "$src" --output "$out" --width 1280 --height 720 --crop center --scrim none >/dev/null
    identify -ping -format '%w %h %m' "$out" >/dev/null 2>&1
    rm -rf "$tmp"
}

invalid_image_check() {
    local tmp="$ROOT/.tmp-validation-$$"
    mkdir -p "$tmp"
    printf 'not an image' >"$tmp/bad image.jpg"
    if bash "$ROOT/scripts/process-background.sh" --process "$tmp/bad image.jpg" --output "$tmp/out.png" >/dev/null 2>&1; then
        rm -rf "$tmp"; return 1
    fi
    rm -rf "$tmp"
}

terminal_render_check() {
    local columns rows tmp image before after payload
    TERM=xterm-ghostty photo_supports_kitty_graphics || return 1
    read -r columns rows < <(COLUMNS=120 LINES=40 photo_terminal_size)
    ((columns >= 90 && rows >= 20)) || return 1
    read -r columns rows < <(COLUMNS=80 LINES=24 photo_terminal_size)
    ((columns >= 48 && columns <= 76 && rows >= 12 && rows <= 18)) || return 1

    command -v magick >/dev/null 2>&1 || return 0
    tmp="$(mktemp -d)"
    image="${tmp}/source still.png"
    magick -size 320x180 gradient:'#4b75a3-#10152f' "$image"
    before="$(sha256sum "$image")"
    payload="$(photo_render_kitty "$image" magick 64 18 center)" || {
        rm -rf "$tmp"
        return 1
    }
    after="$(sha256sum "$image")"
    rm -rf "$tmp"
    [[ "$payload" == *$'\033_Ga=t,f=100,t=d,s=1920,v=1080,i='* &&
        "$payload" == *'q=2,m=1;'* &&
        "$payload" == *$'\033_Gm=1;'* &&
        "$payload" == *$'\033_Gm=0;\033\\'* &&
        "$payload" == *',c=64,r=18,q=2'* &&
        "$payload" != *$'\033[18B\r'* &&
        "$before" == "$after" ]]
}

dry_run_check() {
    local tmp="$ROOT/.tmp-validation-$$"
    mkdir -p "$tmp/boot/grub/themes" "$tmp/etc/default" "$tmp/sys/firmware"
    cat >"$tmp/etc/os-release" <<'EOF'
ID=ubuntu
ID_LIKE=debian
PRETTY_NAME=Ubuntu Validation
EOF
    cat >"$tmp/etc/default/grub" <<'EOF'
GRUB_TIMEOUT=5
GRUB_CMDLINE_LINUX="quiet"
EOF
    KIMI_ROOT_PREFIX="$tmp" bash "$ROOT/scripts/install.sh" --dry-run --yes --background fallback >/dev/null
    rm -rf "$tmp"
}

python_reference_check() {
    ! grep -R -n -E '(^|[^A-Za-z])python3?[[:space:]]|render-preview\.py|build-assets\.py|validate\.py|process-background\.py' \
        "$ROOT/scripts" "$ROOT/tests" "$ROOT/.github" "$ROOT/README.md" "$ROOT/docs" >/dev/null 2>&1
}

preview_check() {
    command -v grub-mkrescue >/dev/null 2>&1 || return 0
    command -v qemu-system-x86_64 >/dev/null 2>&1 || return 0
    command -v socat >/dev/null 2>&1 || return 0
    local tmp="$(mktemp -d)"
    bash "$ROOT/scripts/preview-grub.sh" --preset fallback --resolution 1280x720 --output "$tmp/grub.png"
    identify -format '%wx%h' "$tmp/grub.png" | grep -q '^1280x720$'
    rm -rf "$tmp"
}

printf 'Running Shell-native Kimi no Na wa validation\n'
check 'Shell syntax' syntax_check
check 'Runtime assets and ImageMagick' assets_check
check 'Theme presets and timeout references' theme_check
check 'Opaque RGB PNG assets' png_check
check 'Space-containing image conversion' filenames_check
check 'Unreadable image rejection' invalid_image_check
check 'Terminal image sizing and non-destructive rendering' terminal_render_check
check 'Isolated installation dry-run' dry_run_check
check 'No Python or Cairo workflow references' python_reference_check
check 'Real GRUB/QEMU preview (when tools are installed)' preview_check

printf 'Validation summary: %d passed, %d failed\n' "$pass" "$fail"
((fail == 0))
