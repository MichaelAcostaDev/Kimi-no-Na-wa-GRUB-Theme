#!/usr/bin/env bash
# One-command installer for the Kimi no Na wa GRUB 2 theme.
# Discovers stills in theme/elements/Themes/, converts a copy to a GRUB PNG,
# and installs a single static background. Originals are never overwritten.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

export KIMI_LIBRARY_DIR
export KIMI_GENERATED_DIR

DRY_RUN=0
ASSUME_YES=0
RESOLUTION_VARIANT=""
SCENE="auto"
BACKGROUND_SPEC=""
SET_GFXMODE=0
GFXMODE_VALUE=""

PRESETS_DIR="${KIMI_THEME_SRC_DIR}/presets"
IMAGE_CFG="${KIMI_PROJECT_ROOT}/config/image-processing.conf"

usage() {
    cat <<EOF
Usage: sudo $(basename "$0") [OPTIONS]

Installs the Kimi no Na wa GRUB 2 theme. Place stills in
theme/elements/Themes/, then run this script. Discovery, conversion,
background selection, GRUB configuration, backup, and verification are
handled automatically.

Options:
  --background SPEC        Library image number, filename, or 'fallback'
  --scene NAME             Layout preset: auto (default), tokyo, sky, comet, fallback
  --resolution WxH         Convert to 1280x720, 1920x1080, or 2560x1440
  --set-gfxmode WxH        Optionally set GRUB_GFXMODE="<WxH>,auto"
  --dry-run                Show planned actions without modifying any files
  -y, --yes                Non-interactive (default image, or --background)
  -h, --help               Show this help message
EOF
}

read_image_cfg_key() {
    local key="$1"
    local default="$2"
    local line val=""
    [[ -f "$IMAGE_CFG" ]] || { printf "%s" "$default"; return 0; }
    while IFS= read -r line || [[ -n "$line" ]]; do
        [[ "$line" =~ ^[[:space:]]*${key}= ]] || continue
        val="${line#*=}"
        val="${val%%#*}"
        val="${val%"${val##*[![:space:]]}"}"
        val="${val#"${val%%[![:space:]]*}"}"
    done < "$IMAGE_CFG"
    printf "%s" "${val:-$default}"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        -y|--yes)
            ASSUME_YES=1
            shift
            ;;
        --scene)
            [[ $# -ge 2 ]] || die "--scene requires auto, tokyo, sky, comet, or fallback."
            SCENE="${2,,}"
            shift 2
            ;;
        --background)
            [[ $# -ge 2 ]] || die "--background requires a number, filename, or 'fallback'."
            BACKGROUND_SPEC="$2"
            shift 2
            ;;
        --resolution)
            [[ $# -ge 2 ]] || die "--resolution requires 1280x720, 1920x1080, or 2560x1440."
            RESOLUTION_VARIANT="$2"
            shift 2
            ;;
        --set-gfxmode)
            [[ $# -ge 2 ]] || die "--set-gfxmode requires a mode like 1920x1080."
            SET_GFXMODE=1
            GFXMODE_VALUE="$2"
            [[ "$GFXMODE_VALUE" =~ ^[0-9]+x[0-9]+$ ]] || die "Invalid --set-gfxmode value: ${GFXMODE_VALUE}"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "Unknown option: $1 (try --help)"
            ;;
    esac
done

if [[ -z "$RESOLUTION_VARIANT" ]]; then
    RESOLUTION_VARIANT="$(read_image_cfg_key resolution 1920x1080)"
fi
CROP_GRAVITY="$(read_image_cfg_key crop center)"
SCRIM_MODE="$(read_image_cfg_key scrim none)"

case "$RESOLUTION_VARIANT" in
    1280x720|1920x1080|2560x1440) ;;
    *) die "Unsupported --resolution '${RESOLUTION_VARIANT}'. Choose 1280x720, 1920x1080, or 2560x1440." ;;
esac

case "$SCENE" in
    auto|tokyo|sky|comet|fallback) ;;
    *) die "Unknown --scene '${SCENE}'. Choose auto, tokyo, sky, comet, or fallback." ;;
esac

TARGET_W="${RESOLUTION_VARIANT%x*}"
TARGET_H="${RESOLUTION_VARIANT#*x}"

run_process() {
    python3 "$KIMI_PROCESS_PY" "$@"
}

# 1. Validate root privileges (unless performing a dry-run)
if [[ "$DRY_RUN" -eq 0 ]]; then
    require_root "$@"
fi

# 2-3. Detect distro, boot mode, and actual GRUB paths/commands
detect_distro
detect_boot_mode
detect_grub_env

log_header "Kimi no Na wa GRUB Theme Installer (v${KIMI_VERSION})"
printf "  %-22s %s (%s)\n" "Distribution:" "$DISTRO_NAME" "$DISTRO_ID"
printf "  %-22s %s (Secure Boot: %s)\n" "Boot Mode:" "$BOOT_MODE" "$SECURE_BOOT"
printf "  %-22s %s\n" "GRUB Directory:" "$GRUB_DIR"
printf "  %-22s %s\n" "GRUB Config Path:" "$GRUB_CFG_PATH"
printf "  %-22s %s\n" "Theme Destination:" "$GRUB_THEME_DEST"
printf "  %-22s %s\n" "Config Generator:" "${GRUB_MKCONFIG_DESC:-MISSING}"

# 4. Verify prerequisites and GRUB graphical modules
log_header "Verifying Prerequisites"
validate_theme_source "$KIMI_THEME_SRC_DIR"
log_ok "Theme source assets validated."

[[ -n "$GRUB_MKCONFIG_BIN" ]] || die "No GRUB configuration generator found (update-grub, grub-mkconfig, grub2-mkconfig)."
log_ok "Config generator found: ${GRUB_MKCONFIG_BIN}"

[[ -f "$KIMI_DEFAULT_GRUB_FILE" ]] || die "Missing GRUB defaults file: ${KIMI_DEFAULT_GRUB_FILE}"
log_ok "GRUB defaults file found: ${KIMI_DEFAULT_GRUB_FILE}"

mod_status="$(check_grub_modules)"
if [[ "$mod_status" == "ok" ]]; then
    log_ok "Required GRUB modules present (gfxmenu, gfxterm, png, font)."
elif [[ "$mod_status" == "unknown" ]]; then
    log_warn "Could not verify GRUB module files automatically; continuing."
else
    die "Missing required GRUB graphical module(s): ${mod_status#missing:}"
fi

cur_term="$(get_grub_default_key "GRUB_TERMINAL_OUTPUT")"
cur_term_legacy="$(get_grub_default_key "GRUB_TERMINAL")"
if [[ "$cur_term" == *"console"* || "$cur_term_legacy" == *"console"* ]]; then
    log_warn "GRUB_TERMINAL_OUTPUT contains 'console'. Graphical themes require 'gfxterm'."
    log_warn "Edit ${KIMI_DEFAULT_GRUB_FILE} to enable gfxterm after reviewing docs/COMPATIBILITY.md."
fi

cur_style="$(get_grub_default_key "GRUB_TIMEOUT_STYLE")"
if [[ "$cur_style" == "hidden" || "$cur_style" == "countdown" ]]; then
    log_warn "GRUB_TIMEOUT_STYLE is '${cur_style}'. Your boot menu may stay hidden unless you press Esc/Shift."
fi

if [[ "$SECURE_BOOT" == "enabled" ]]; then
    log_warn "Secure Boot is ENABLED: custom .pf2 fonts may be restricted by UEFI lockdown on some distros."
    log_warn "See docs/COMPATIBILITY.md for details. This installer will NOT modify Secure Boot."
fi

# 5. Discover personal stills
log_header "Image Library"
mkdir -p "$KIMI_LIBRARY_DIR"
log_info "Looking for JPEG, PNG, and WebP files in: ${KIMI_LIBRARY_DIR}"

LIB_LIST="$(run_process --list --library "$KIMI_LIBRARY_DIR" 2>/dev/null || true)"
LIB_COUNT=0
if [[ -n "$LIB_LIST" ]]; then
    LIB_COUNT="$(printf "%s\n" "$LIB_LIST" | grep -c . || true)"
fi

declare -a LIB_PATHS=()
declare -a LIB_NAMES=()
declare -a LIB_PRESETS=()
if [[ "$LIB_COUNT" -gt 0 ]]; then
    while IFS='|' read -r idx64 path64 name64 preset64 rest64; do
        [[ -n "$idx64" ]] || continue
        idx="$(printf '%s' "$idx64" | base64 -d)"
        path="$(printf '%s' "$path64" | base64 -d)"
        name="$(printf '%s' "$name64" | base64 -d)"
        preset="$(printf '%s' "$preset64" | base64 -d)"
        rest="$(printf '%s' "$rest64" | base64 -d)"
        [[ -n "$idx" ]] || continue
        if [[ "${rest:-}" == unreadable:* ]]; then
            log_warn "Skipping unreadable image: ${name}"
            printf "      %s\n" "${rest}"
            continue
        fi
        LIB_PATHS+=("$path")
        LIB_NAMES+=("$name")
        LIB_PRESETS+=("$preset")
        if [[ -n "${rest:-}" ]]; then
            printf "  %s) %s  (%s)\n" "$(( ${#LIB_PATHS[@]} ))" "$name" "$rest"
        else
            printf "  %s) %s\n" "$(( ${#LIB_PATHS[@]} ))" "$name"
        fi
    done <<< "$LIB_LIST"
    LIB_COUNT=${#LIB_PATHS[@]}
    log_ok "Discovered ${LIB_COUNT} usable image(s)."
else
    log_warn "No supported images found in theme/elements/Themes/."
    log_warn "Add JPEG, PNG, or WebP stills to that folder, then re-run this installer."
    log_warn "The bundled fallback requires explicit confirmation."
fi

SELECTED_SCENE=""
SELECTED_BG=""
SELECTED_PRESET=""
SELECTED_SOURCE=""
SELECTED_NAME=""
NEEDS_PROCESS=0

want_fallback() {
    [[ "${BACKGROUND_SPEC,,}" == "fallback" || "$SCENE" == "fallback" ]]
}

if want_fallback; then
    SELECTED_SCENE="fallback"
    SELECTED_BG="${KIMI_THEME_SRC_DIR}/background.png"
    SELECTED_NAME="fallback slate"
    SELECTED_PRESET="${PRESETS_DIR}/fallback.txt"
elif [[ "$LIB_COUNT" -eq 0 ]]; then
    log_warn "No personal photographs were found in ${KIMI_LIBRARY_DIR}."
    if [[ "$ASSUME_YES" -eq 1 && -z "$BACKGROUND_SPEC" ]]; then
        if [[ ! -t 0 ]]; then
            die "No personal photographs are available. Re-run with --background fallback to confirm fallback installation, or add a JPG, JPEG, PNG, or WebP file to theme/elements/Themes/."
        fi
    fi
    if [[ -t 0 && -z "$BACKGROUND_SPEC" ]]; then
        printf "\n"
        read -r -p "Install the bundled fallback slate instead? [y/N]: " reply
        case "${reply:-N}" in
            [Yy]|[Yy][Ee][Ss]) ;;
            *) log_info "Installation cancelled. Add photographs to theme/elements/Themes/ and re-run the installer."; exit 0 ;;
        esac
    fi
    SELECTED_SCENE="fallback"
    SELECTED_BG="${KIMI_THEME_SRC_DIR}/background.png"
    SELECTED_NAME="fallback slate"
    SELECTED_PRESET="${PRESETS_DIR}/fallback.txt"
else
    choice=""
    if [[ -n "$BACKGROUND_SPEC" ]]; then
        choice="$BACKGROUND_SPEC"
    elif [[ "$LIB_COUNT" -eq 1 ]]; then
        choice="1"
        log_info "Only one image found; selecting it automatically."
    elif [[ "$ASSUME_YES" -eq 1 || ! -t 0 ]]; then
        choice="1"
        log_info "Non-interactive mode: using the first library image as the default."
    else
        printf "\n"
        read -r -p "Select background [1-${LIB_COUNT}] (default 1): " reply
        choice="${reply:-1}"
    fi

    selected_index=""
    if [[ "$choice" =~ ^[0-9]+$ ]]; then
        if [[ "$choice" -ge 1 && "$choice" -le "$LIB_COUNT" ]]; then
            selected_index=$((choice - 1))
        else
            die "Invalid selection '${choice}'. Choose a number between 1 and ${LIB_COUNT}."
        fi
    else
        for i in "${!LIB_NAMES[@]}"; do
            if [[ "${LIB_NAMES[$i]}" == "$choice" || "${LIB_NAMES[$i]}" == *"$choice"* ]]; then
                if [[ -n "$selected_index" ]]; then
                    die "Background '${choice}' is ambiguous. Use the numbered selection."
                fi
                selected_index="$i"
            fi
        done
        [[ -n "$selected_index" ]] || die "No library image matching '${choice}'."
    fi

    SELECTED_SOURCE="${LIB_PATHS[$selected_index]}"
    SELECTED_NAME="${LIB_NAMES[$selected_index]}"
    NEEDS_PROCESS=1
    if [[ "$SCENE" == "auto" ]]; then
        SELECTED_SCENE="${LIB_PRESETS[$selected_index]}"
    else
        SELECTED_SCENE="$SCENE"
    fi
    log_ok "Selected background: ${SELECTED_NAME}"
fi

case "$SELECTED_SCENE" in
    tokyo) SELECTED_PRESET="${PRESETS_DIR}/tokyo.txt" ;;
    sky|comet) SELECTED_PRESET="${PRESETS_DIR}/sky.txt" ;;
    fallback) SELECTED_PRESET="${PRESETS_DIR}/fallback.txt" ;;
    *) SELECTED_PRESET="${KIMI_THEME_SRC_DIR}/theme.txt" ;;
esac
[[ -f "$SELECTED_PRESET" ]] || SELECTED_PRESET="${KIMI_THEME_SRC_DIR}/theme.txt"

if [[ "$NEEDS_PROCESS" -eq 1 ]]; then
    if ! proc_name="$(run_process --check-deps --distro-id "$DISTRO_ID")"; then
        log_error "Cannot convert '${SELECTED_NAME}' without an image processor."
        run_process --check-deps --distro-id "$DISTRO_ID" || true
        die "Install ImageMagick or Pillow, then re-run the installer. Originals were not modified."
    fi
    log_ok "Image processor available: ${proc_name}"
fi

printf "  %-22s %s\n" "Selected Image:" "$SELECTED_NAME"
printf "  %-22s %s\n" "Layout Preset:" "$(basename "$SELECTED_PRESET")"
printf "  %-22s %s\n" "Target Resolution:" "$RESOLUTION_VARIANT"
if [[ "$SET_GFXMODE" -eq 1 ]]; then
    printf "  %-22s %s,auto\n" "Set GRUB_GFXMODE:" "$GFXMODE_VALUE"
fi

theme_cfg_value="$(strip_root_prefix "${GRUB_THEME_DEST}/theme.txt")"
if [[ "$DRY_RUN" -eq 1 ]]; then
    log_header "Dry Run Plan (no changes made)"
    step=1
    log_info "${step}. Back up ${KIMI_DEFAULT_GRUB_FILE} and snapshot ${GRUB_CFG_PATH} under ${KIMI_BACKUP_ROOT}/"
    step=$((step + 1))
    if [[ "$NEEDS_PROCESS" -eq 1 ]]; then
        log_info "${step}. Convert a copy of '${SELECTED_NAME}' to an opaque RGB PNG at ${RESOLUTION_VARIANT} (original unchanged)"
        step=$((step + 1))
    fi
    log_info "${step}. Copy runtime theme files into ${GRUB_THEME_DEST}/ (excluding original library stills)"
    step=$((step + 1))
    log_info "${step}. Set GRUB_THEME=\"${theme_cfg_value}\" in ${KIMI_DEFAULT_GRUB_FILE}"
    if [[ "$SET_GFXMODE" -eq 1 ]]; then
        step=$((step + 1))
        log_info "${step}. Set GRUB_GFXMODE=\"${GFXMODE_VALUE},auto\" in ${KIMI_DEFAULT_GRUB_FILE}"
    fi
    step=$((step + 1))
    log_info "${step}. Run: ${GRUB_MKCONFIG_DESC}"
    step=$((step + 1))
    log_info "${step}. Verify generated ${GRUB_CFG_PATH} references the theme and fonts"
    exit 0
fi

check_dir="$GRUB_DIR"
[[ -d "$check_dir" ]] || check_dir="$(dirname "$check_dir")"
if [[ -d "$check_dir" ]]; then
    avail_kb="$(df -Pk "$check_dir" 2>/dev/null | awk 'NR==2 {print $4}' || echo 0)"
    if [[ "$avail_kb" -lt 8192 ]]; then
        die "Insufficient free space on ${check_dir} ($((avail_kb / 1024)) MiB free; need at least 8 MiB)."
    fi
fi

if [[ "$ASSUME_YES" -eq 0 && -t 0 ]]; then
    printf "\n"
    read -r -p "Proceed with backup and installation using '${SELECTED_NAME}'? [Y/n] " reply
    case "${reply:-Y}" in
        [Yy]|[Yy][Ee][Ss]|"") ;;
        *)
            log_info "Installation cancelled by user. No files were modified."
            exit 0
            ;;
    esac
fi

# 6. Process selected image into a GRUB PNG (never overwrites the original)
if [[ "$NEEDS_PROCESS" -eq 1 ]]; then
    log_header "Processing Background"
    mkdir -p "$KIMI_GENERATED_DIR"
    processed_out="${KIMI_GENERATED_DIR}/install-background-${RESOLUTION_VARIANT}.png"
    if ! converted="$(run_process --process "$SELECTED_SOURCE" --output "$processed_out" \
        --width "$TARGET_W" --height "$TARGET_H" --crop "$CROP_GRAVITY" --scrim "$SCRIM_MODE")"; then
        die "Failed to convert '${SELECTED_NAME}'. The original file was not changed."
    fi
    SELECTED_BG="$converted"
    log_ok "Converted a copy to opaque RGB PNG: ${SELECTED_BG}"
    log_info "Original library file left untouched: ${SELECTED_SOURCE}"
fi

if [[ -f "$KIMI_MANIFEST_FILE" ]]; then
    prev_theme="$(read_env_value "$KIMI_MANIFEST_FILE" "PREVIOUS_GRUB_THEME")"
    prev_gfxmode="$(read_env_value "$KIMI_MANIFEST_FILE" "PREVIOUS_GRUB_GFXMODE")"
    log_info "Existing Kimi no Na wa installation detected; refreshing theme while preserving original pre-install settings."
else
    prev_theme="$(get_grub_default_key "GRUB_THEME")"
    prev_gfxmode="$(get_grub_default_key "GRUB_GFXMODE")"
fi

# 8. Back up relevant configuration files before writes
log_header "Creating Safety Backup"
backup_dir="$(create_backup "pre-install")"
backup_id="$(basename "$backup_dir")"
log_ok "Backup saved to: ${backup_dir}"

# 7. Install theme cleanly (runtime assets only — no original library stills)
log_header "Installing Theme Files"
assert_safe_theme_path "$GRUB_THEME_DEST"
mkdir -p "$GRUB_THEMES_BASE"

staging_dir="$(mktemp -d "${GRUB_THEMES_BASE}/.${KIMI_THEME_NAME}.staging.XXXXXX")"
cleanup_staging() {
    if [[ -n "${staging_dir:-}" && -d "$staging_dir" ]]; then
        rm -rf "$staging_dir"
    fi
}
trap cleanup_staging EXIT

cp "$SELECTED_PRESET" "${staging_dir}/theme.txt"
cp "$SELECTED_BG" "${staging_dir}/background.png"
mkdir -p "${staging_dir}/elements" "${staging_dir}/icons"
for item in "${KIMI_THEME_SRC_DIR}/elements/"*; do
    [[ -e "$item" ]] || continue
    [[ "$(basename "$item")" == "Themes" ]] && continue
    cp -r "$item" "${staging_dir}/elements/"
done
cp -r "${KIMI_THEME_SRC_DIR}/icons/." "${staging_dir}/icons/"
for pf2 in "${KIMI_THEME_SRC_DIR}"/*.pf2; do
    [[ -f "$pf2" ]] || continue
    cp "$pf2" "${staging_dir}/"
done

find "$staging_dir" -type d -exec chmod 755 {} +
find "$staging_dir" -type f -exec chmod 644 {} +

rm -rf "$GRUB_THEME_DEST"
mv "$staging_dir" "$GRUB_THEME_DEST"
staging_dir=""
log_ok "Theme installed to: ${GRUB_THEME_DEST}"
log_info "GRUB desktop image: background.png (from ${SELECTED_NAME})"

# 9-10. Configure GRUB_THEME safely
log_header "Updating GRUB Configuration"
set_grub_default_key "GRUB_THEME" "$theme_cfg_value"
log_ok "Set GRUB_THEME=\"${theme_cfg_value}\" in ${KIMI_DEFAULT_GRUB_FILE}"

gfxmode_modified="false"
if [[ "$SET_GFXMODE" -eq 1 ]]; then
    set_grub_default_key "GRUB_GFXMODE" "${GFXMODE_VALUE},auto"
    gfxmode_modified="true"
    log_ok "Set GRUB_GFXMODE=\"${GFXMODE_VALUE},auto\" in ${KIMI_DEFAULT_GRUB_FILE}"
fi

# 11. Regenerate grub.cfg using distribution-appropriate command
if ! run_grub_mkconfig; then
    log_error "GRUB config regeneration failed! Restoring /etc/default/grub from backup..."
    cp -a "${backup_dir}/default-grub" "$KIMI_DEFAULT_GRUB_FILE"
    rm -rf "$GRUB_THEME_DEST"
    die "Installation rolled back safely. Inspect the error above before retrying." 1
fi

# 12. Validate generated configuration
log_header "Validating Installation"
[[ -f "${GRUB_THEME_DEST}/theme.txt" ]] || die "Installed theme.txt missing!"
[[ -f "${GRUB_THEME_DEST}/background.png" ]] || die "Installed background.png missing!"
if [[ -d "${GRUB_THEME_DEST}/elements/Themes" ]]; then
    die "Original library stills were copied into the GRUB theme directory; aborting."
fi
if [[ -f "$GRUB_CFG_PATH" ]]; then
    if grep -q "${KIMI_THEME_NAME}/theme.txt" "$GRUB_CFG_PATH"; then
        log_ok "Verified ${GRUB_CFG_PATH} references ${KIMI_THEME_NAME}/theme.txt"
    else
        log_warn "${GRUB_CFG_PATH} does not appear to reference ${KIMI_THEME_NAME}/theme.txt."
    fi
    if grep -q "insmod gfxmenu" "$GRUB_CFG_PATH"; then
        log_ok "Verified 'insmod gfxmenu' is present in ${GRUB_CFG_PATH}"
    fi
    if grep -q "insmod png" "$GRUB_CFG_PATH"; then
        log_ok "Verified 'insmod png' is present in ${GRUB_CFG_PATH}"
    fi
    if grep -q "loadfont.*noto-sans-regular-19.pf2" "$GRUB_CFG_PATH"; then
        log_ok "Verified custom PFF2 font loading in ${GRUB_CFG_PATH}"
    fi
fi

mkdir -p "$KIMI_STATE_DIR"
cat > "$KIMI_MANIFEST_FILE" <<EOF
INSTALL_VERSION="${KIMI_VERSION}"
INSTALL_TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
INSTALLED_THEME_DIR="${GRUB_THEME_DEST}"
INSTALLED_GRUB_THEME_VALUE="${theme_cfg_value}"
INSTALLED_SCENE="${SELECTED_SCENE}"
INSTALLED_BACKGROUND="${SELECTED_NAME}"
PREVIOUS_GRUB_THEME="${prev_theme}"
PREVIOUS_GRUB_GFXMODE="${prev_gfxmode}"
GFXMODE_MODIFIED="${gfxmode_modified}"
BACKUP_ID="${backup_id}"
GRUB_DIR="${GRUB_DIR}"
GRUB_CFG_PATH="${GRUB_CFG_PATH}"
DISTRO_ID="${DISTRO_ID}"
BOOT_MODE="${BOOT_MODE}"
EOF
chmod 600 "$KIMI_MANIFEST_FILE" 2>/dev/null || true

log_header "Installation Complete"
log_ok "Kimi no Na wa GRUB theme v${KIMI_VERSION} installed."
log_info "Background: ${SELECTED_NAME}"
log_info "Backup ID: ${backup_id} (restore anytime with: sudo ./scripts/restore.sh --id ${backup_id})"
log_info "To use a different still later, run this installer again and choose another image."
log_info "Uninstall anytime with: sudo ./scripts/uninstall.sh"
