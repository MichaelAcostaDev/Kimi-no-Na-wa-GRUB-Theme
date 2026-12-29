#!/usr/bin/env bash
# Safe uninstaller for Kimi no Na wa GRUB theme.
# Removes ONLY files installed by this project and restores the previous
# GRUB_THEME value without discarding unrelated /etc/default/grub edits.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

DRY_RUN=0
ASSUME_YES=0

usage() {
    cat <<EOF
Usage: sudo $(basename "$0") [OPTIONS]

Safely removes the Kimi no Na wa GRUB theme, restores your previous
GRUB_THEME setting (preserving unrelated configuration changes), and
regenerates grub.cfg.

Options:
  --dry-run   Show planned actions without modifying any files
  -y, --yes   Do not prompt for interactive confirmation
  -h, --help  Show this help message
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
        -h|--help)
            usage
            exit 0
            ;;
        *)
            die "Unknown option: $1 (try --help)"
            ;;
    esac
done

if [[ "$DRY_RUN" -eq 0 ]]; then
    require_root "$@"
fi

detect_distro
detect_boot_mode
detect_grub_env

log_header "Kimi no Na wa GRUB Theme Uninstaller"

# Load manifest if present
THEME_TO_REMOVE="$GRUB_THEME_DEST"
PREV_THEME=""
PREV_GFXMODE=""
GFXMODE_MODIFIED="false"
INSTALLED_THEME_VAL=""

if [[ -f "$KIMI_MANIFEST_FILE" ]]; then
    manifest_dir="$(read_env_value "$KIMI_MANIFEST_FILE" "INSTALLED_THEME_DIR")"
    [[ -n "$manifest_dir" ]] && THEME_TO_REMOVE="$manifest_dir"
    INSTALLED_THEME_VAL="$(read_env_value "$KIMI_MANIFEST_FILE" "INSTALLED_GRUB_THEME_VALUE")"
    PREV_THEME="$(read_env_value "$KIMI_MANIFEST_FILE" "PREVIOUS_GRUB_THEME")"
    PREV_GFXMODE="$(read_env_value "$KIMI_MANIFEST_FILE" "PREVIOUS_GRUB_GFXMODE")"
    GFXMODE_MODIFIED="$(read_env_value "$KIMI_MANIFEST_FILE" "GFXMODE_MODIFIED")"
    log_info "Loaded install manifest: ${KIMI_MANIFEST_FILE}"
else
    log_warn "Install manifest not found at ${KIMI_MANIFEST_FILE}."
    log_warn "Will check detected path (${THEME_TO_REMOVE}) and current GRUB_THEME safely."
fi

# Verify theme path strictly before touching anything
assert_safe_theme_path "$THEME_TO_REMOVE"

CUR_THEME="$(get_grub_default_key "GRUB_THEME")"
WILL_UPDATE_THEME=0
if [[ -n "$INSTALLED_THEME_VAL" && "$CUR_THEME" == "$INSTALLED_THEME_VAL" ]]; then
    WILL_UPDATE_THEME=1
elif [[ "$CUR_THEME" == *"/themes/${KIMI_THEME_NAME}/theme.txt" ]]; then
    WILL_UPDATE_THEME=1
elif [[ -n "$CUR_THEME" ]]; then
    log_warn "Current GRUB_THEME ('${CUR_THEME}') does not point to Kimi no Na wa; leaving it untouched."
fi

printf "  %-22s %s\n" "Theme Directory:" "$THEME_TO_REMOVE"
printf "  %-22s %s\n" "Current GRUB_THEME:" "${CUR_THEME:-<unset>}"
if [[ "$WILL_UPDATE_THEME" -eq 1 ]]; then
    printf "  %-22s %s\n" "Restore GRUB_THEME:" "${PREV_THEME:-<remove / unset>}"
fi
printf "  %-22s %s\n" "Config Generator:" "${GRUB_MKCONFIG_DESC:-MISSING}"

if [[ "$DRY_RUN" -eq 1 ]]; then
    log_header "Dry Run Plan (no changes made)"
    if [[ -d "$THEME_TO_REMOVE" ]]; then
        log_info "1. Remove theme directory: ${THEME_TO_REMOVE}"
    else
        log_info "1. Theme directory not present (nothing to delete): ${THEME_TO_REMOVE}"
    fi
    if [[ "$WILL_UPDATE_THEME" -eq 1 ]]; then
        if [[ -n "$PREV_THEME" ]]; then
            log_info "2. Restore GRUB_THEME=\"${PREV_THEME}\" in ${KIMI_DEFAULT_GRUB_FILE}"
        else
            log_info "2. Remove GRUB_THEME entry from ${KIMI_DEFAULT_GRUB_FILE}"
        fi
    fi
    if [[ "$GFXMODE_MODIFIED" == "true" ]]; then
        if [[ -n "$PREV_GFXMODE" ]]; then
            log_info "3. Restore GRUB_GFXMODE=\"${PREV_GFXMODE}\" in ${KIMI_DEFAULT_GRUB_FILE}"
        else
            log_info "3. Remove GRUB_GFXMODE entry from ${KIMI_DEFAULT_GRUB_FILE}"
        fi
    fi
    log_info "4. Regenerate GRUB config via: ${GRUB_MKCONFIG_DESC}"
    exit 0
fi

if [[ "$ASSUME_YES" -eq 0 && -t 0 ]]; then
    printf "\n"
    read -r -p "Proceed with uninstalling Kimi no Na wa GRUB theme? [Y/n] " reply
    case "${reply:-Y}" in
        [Yy]|[Yy][Ee][Ss]|"") ;;
        *)
            log_info "Uninstallation cancelled. No files were modified."
            exit 0
            ;;
    esac
fi

# Create safety backup before modifying configuration
log_header "Creating Pre-Uninstall Backup"
backup_dir="$(create_backup "pre-uninstall")"
log_ok "Backup saved to: ${backup_dir}"

# Update /etc/default/grub surgically (preserving all unrelated settings)
log_header "Restoring Previous Theme Setting"
if [[ "$WILL_UPDATE_THEME" -eq 1 ]]; then
    if [[ -n "$PREV_THEME" ]]; then
        # Warn if previous theme file no longer exists on disk
        prev_check="${KIMI_ROOT_PREFIX}${PREV_THEME}"
        if [[ ! -f "$prev_check" ]]; then
            log_warn "Previous theme file '${PREV_THEME}' does not exist; clearing GRUB_THEME instead to avoid broken references."
            remove_grub_default_key "GRUB_THEME"
        else
            set_grub_default_key "GRUB_THEME" "$PREV_THEME"
            log_ok "Restored GRUB_THEME=\"${PREV_THEME}\""
        fi
    else
        remove_grub_default_key "GRUB_THEME"
        log_ok "Removed GRUB_THEME from ${KIMI_DEFAULT_GRUB_FILE}"
    fi
fi

if [[ "$GFXMODE_MODIFIED" == "true" ]]; then
    if [[ -n "$PREV_GFXMODE" ]]; then
        set_grub_default_key "GRUB_GFXMODE" "$PREV_GFXMODE"
        log_ok "Restored GRUB_GFXMODE=\"${PREV_GFXMODE}\""
    else
        remove_grub_default_key "GRUB_GFXMODE"
        log_ok "Removed GRUB_GFXMODE from ${KIMI_DEFAULT_GRUB_FILE}"
    fi
fi

# Remove only our theme directory
if [[ -d "$THEME_TO_REMOVE" ]]; then
    rm -rf "$THEME_TO_REMOVE"
    log_ok "Removed theme directory: ${THEME_TO_REMOVE}"
else
    log_info "Theme directory already absent: ${THEME_TO_REMOVE}"
fi

# Regenerate grub.cfg safely (never overwrite grub.cfg directly)
log_header "Regenerating GRUB Configuration"
if ! run_grub_mkconfig; then
    log_error "GRUB config regeneration failed! Restoring /etc/default/grub from pre-uninstall backup..."
    cp -a "${backup_dir}/default-grub" "$KIMI_DEFAULT_GRUB_FILE"
    die "Recovery stopped safely. Inspect ${backup_dir} and run your distro's mkconfig manually." 1
fi

# Validate removal
if [[ -f "$GRUB_CFG_PATH" ]] && grep -q "${KIMI_THEME_NAME}/theme.txt" "$GRUB_CFG_PATH"; then
    log_warn "${GRUB_CFG_PATH} still mentions ${KIMI_THEME_NAME}/theme.txt; verify /etc/default/grub and /etc/grub.d/."
else
    log_ok "Verified ${GRUB_CFG_PATH} no longer references ${KIMI_THEME_NAME}."
fi

# Clean up manifest (keep backups intact for recovery)
rm -f "$KIMI_MANIFEST_FILE"
rmdir "$KIMI_STATE_DIR" 2>/dev/null || true

log_header "Uninstall Complete"
log_ok "Kimi no Na wa GRUB theme has been safely removed."
log_info "Your boot entries were preserved and backups remain in ${KIMI_BACKUP_ROOT}/"
