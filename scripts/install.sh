#!/usr/bin/env bash
# Safe, automated, cross-distribution installer for Kimi no Na wa GRUB theme.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

DRY_RUN=0
ASSUME_YES=0
RESOLUTION_VARIANT=""
SET_GFXMODE=0
GFXMODE_VALUE=""

usage() {
    cat <<EOF
Usage: sudo $(basename "$0") [OPTIONS]

Installs the Kimi no Na wa GRUB 2 theme safely while preserving all existing
boot entries and unrelated /etc/default/grub configuration.

Options:
  --dry-run                Show planned actions without modifying any files
  -y, --yes                Do not prompt for interactive confirmation
  --resolution WxH         Use pre-rendered background variant:
                             1280x720, 1920x1080 (default), or 2560x1440
  --set-gfxmode WxH        Optionally set GRUB_GFXMODE="<WxH>,auto" safely
  -h, --help               Show this help message
EOF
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

# 1. Validate root privileges (unless performing a dry-run)
if [[ "$DRY_RUN" -eq 0 ]]; then
    require_root "$@"
fi

# 2-5. Detect distro, boot mode, and actual GRUB paths/commands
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
if [[ -n "$RESOLUTION_VARIANT" ]]; then
    printf "  %-22s %s\n" "Background Variant:" "$RESOLUTION_VARIANT"
fi
if [[ "$SET_GFXMODE" -eq 1 ]]; then
    printf "  %-22s %s,auto\n" "Set GRUB_GFXMODE:" "$GFXMODE_VALUE"
fi

# Resolve optional background variant
BG_OVERRIDE=""
if [[ -n "$RESOLUTION_VARIANT" ]]; then
    case "$RESOLUTION_VARIANT" in
        1920x1080)
            BG_OVERRIDE="${KIMI_THEME_SRC_DIR}/background.png"
            ;;
        1280x720|2560x1440)
            BG_OVERRIDE="${KIMI_THEME_SRC_DIR}/backgrounds/twilight-${RESOLUTION_VARIANT}.png"
            [[ -f "$BG_OVERRIDE" ]] || die "Variant image missing: ${BG_OVERRIDE}"
            ;;
        *)
            die "Unsupported --resolution '${RESOLUTION_VARIANT}'. Choose 1280x720, 1920x1080, or 2560x1440."
            ;;
    esac
fi

# 6. Verify prerequisites, theme source, and GRUB graphical modules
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

# Advisory checks (non-destructive: warn without silently overriding user preferences)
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

# Dry-run exit before any writes
theme_cfg_value="$(strip_root_prefix "${GRUB_THEME_DEST}/theme.txt")"
if [[ "$DRY_RUN" -eq 1 ]]; then
    log_header "Dry Run Plan (no changes made)"
    step=1
    log_info "${step}. Back up ${KIMI_DEFAULT_GRUB_FILE} and snapshot ${GRUB_CFG_PATH} under ${KIMI_BACKUP_ROOT}/"
    step=$((step + 1))
    log_info "${step}. Copy theme files into ${GRUB_THEME_DEST}/"
    [[ -n "$BG_OVERRIDE" ]] && log_info "   (using background variant: ${BG_OVERRIDE})"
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
    step=$((step + 1))
    log_info "${step}. Save install manifest to ${KIMI_MANIFEST_FILE}"
    exit 0
fi

# Check free disk space on target /boot filesystem
check_dir="$GRUB_DIR"
[[ -d "$check_dir" ]] || check_dir="$(dirname "$check_dir")"
if [[ -d "$check_dir" ]]; then
    avail_kb="$(df -Pk "$check_dir" 2>/dev/null | awk 'NR==2 {print $4}' || echo 0)"
    if [[ "$avail_kb" -lt 8192 ]]; then
        die "Insufficient free space on ${check_dir} ($((avail_kb / 1024)) MiB free; need at least 8 MiB)."
    fi
fi

# Optional confirmation prompt when interactive
if [[ "$ASSUME_YES" -eq 0 && -t 0 ]]; then
    printf "\n"
    read -r -p "Proceed with backing up GRUB config and installing to ${GRUB_THEME_DEST}? [Y/n] " reply
    case "${reply:-Y}" in
        [Yy]|[Yy][Ee][Ss]|"") ;;
        *)
            log_info "Installation cancelled by user. No files were modified."
            exit 0
            ;;
    esac
fi

# Preserve original GRUB_THEME from before first install (handles idempotent re-installs cleanly)
if [[ -f "$KIMI_MANIFEST_FILE" ]]; then
    prev_theme="$(read_env_value "$KIMI_MANIFEST_FILE" "PREVIOUS_GRUB_THEME")"
    prev_gfxmode="$(read_env_value "$KIMI_MANIFEST_FILE" "PREVIOUS_GRUB_GFXMODE")"
    log_info "Existing Kimi no Na wa installation detected; refreshing theme while preserving original pre-install settings."
else
    prev_theme="$(get_grub_default_key "GRUB_THEME")"
    prev_gfxmode="$(get_grub_default_key "GRUB_GFXMODE")"
fi

# 7. Back up relevant configuration files
log_header "Creating Safety Backup"
backup_dir="$(create_backup "pre-install")"
backup_id="$(basename "$backup_dir")"
log_ok "Backup saved to: ${backup_dir}"

# 8. Install theme cleanly (copy only runtime theme files, exclude alternate backgrounds/)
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

cp -r "${KIMI_THEME_SRC_DIR}/theme.txt" "${staging_dir}/theme.txt"
cp -r "${KIMI_THEME_SRC_DIR}/background.png" "${staging_dir}/background.png"
cp -r "${KIMI_THEME_SRC_DIR}/elements" "${staging_dir}/elements"
cp -r "${KIMI_THEME_SRC_DIR}/icons" "${staging_dir}/icons"
for pf2 in "${KIMI_THEME_SRC_DIR}"/*.pf2; do
    [[ -f "$pf2" ]] || continue
    cp "$pf2" "${staging_dir}/"
done

if [[ -n "$BG_OVERRIDE" && "$BG_OVERRIDE" != "${KIMI_THEME_SRC_DIR}/background.png" ]]; then
    cp "$BG_OVERRIDE" "${staging_dir}/background.png"
    log_info "Applied ${RESOLUTION_VARIANT} background variant."
fi

# Normalize permissions (world-readable files, traversable directories)
find "$staging_dir" -type d -exec chmod 755 {} +
find "$staging_dir" -type f -exec chmod 644 {} +

# Replace previous installation of ONLY this theme atomically
rm -rf "$GRUB_THEME_DEST"
mv "$staging_dir" "$GRUB_THEME_DEST"
staging_dir=""
log_ok "Theme installed to: ${GRUB_THEME_DEST}"

# 9-10. Configure GRUB_THEME safely (preserving all unrelated settings)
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
if [[ -f "$GRUB_CFG_PATH" ]]; then
    if grep -q "${KIMI_THEME_NAME}/theme.txt" "$GRUB_CFG_PATH"; then
        log_ok "Verified ${GRUB_CFG_PATH} references ${KIMI_THEME_NAME}/theme.txt"
    else
        log_warn "${GRUB_CFG_PATH} does not appear to reference ${KIMI_THEME_NAME}/theme.txt."
        log_warn "Check that GRUB_TERMINAL_OUTPUT is not set to 'console' and that ${GRUB_THEME_DEST} is readable by GRUB."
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

# Write installation manifest for safe surgical uninstall
mkdir -p "$KIMI_STATE_DIR"
cat > "$KIMI_MANIFEST_FILE" <<EOF
INSTALL_VERSION="${KIMI_VERSION}"
INSTALL_TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
INSTALLED_THEME_DIR="${GRUB_THEME_DEST}"
INSTALLED_GRUB_THEME_VALUE="${theme_cfg_value}"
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

# 13. Done
log_header "Installation Complete"
log_ok "Kimi no Na wa GRUB theme v${KIMI_VERSION} installed successfully."
log_info "Backup ID: ${backup_id} (restore anytime with: sudo ./scripts/restore.sh --id ${backup_id})"
log_info "Uninstall anytime with: sudo ./scripts/uninstall.sh"
log_info "Reboot when ready to experience the new boot menu."
