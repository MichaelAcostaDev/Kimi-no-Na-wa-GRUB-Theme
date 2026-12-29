#!/usr/bin/env bash
# Discover, verify, and restore GRUB configuration backups safely.
# Never overwrites grub.cfg directly — always regenerates via mkconfig.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

LIST_ONLY=0
USE_LATEST=0
BACKUP_ID=""
ASSUME_YES=0

usage() {
    cat <<EOF
Usage: sudo $(basename "$0") [OPTIONS]

Safely restores /etc/default/grub from a checksum-verified backup and
regenerates grub.cfg using your distribution's GRUB generator.

Options:
  --list         List available backups (does not require root if readable)
  --latest       Restore from the most recent backup
  --id ID        Restore from a specific backup ID (directory name)
  -y, --yes      Do not prompt for interactive confirmation
  -h, --help     Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --list)
            LIST_ONLY=1
            shift
            ;;
        --latest)
            USE_LATEST=1
            shift
            ;;
        --id)
            [[ $# -ge 2 ]] || die "--id requires a backup ID."
            BACKUP_ID="$2"
            shift 2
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

list_backups() {
    if [[ ! -d "$KIMI_BACKUP_ROOT" ]]; then
        log_info "No backup directory found at ${KIMI_BACKUP_ROOT}."
        return 1
    fi
    local found=0
    local entry meta ts reason prev_theme
    while IFS= read -r entry; do
        [[ -d "$entry" ]] || continue
        meta="${entry}/metadata.env"
        ts="$(read_env_value "$meta" "BACKUP_TIMESTAMP")"
        reason="$(read_env_value "$meta" "BACKUP_REASON")"
        prev_theme="$(read_env_value "$meta" "PREVIOUS_GRUB_THEME")"
        printf "  %-34s %-18s %-14s theme=%s\n" \
            "$(basename "$entry")" "${ts:-unknown}" "${reason:-unknown}" "${prev_theme:-<unset>}"
        found=1
    done < <(find "$KIMI_BACKUP_ROOT" -mindepth 1 -maxdepth 1 -type d | sort -r)

    if [[ "$found" -eq 0 ]]; then
        log_info "No backups available in ${KIMI_BACKUP_ROOT}."
        return 1
    fi
    return 0
}

if [[ "$LIST_ONLY" -eq 1 ]]; then
    log_header "Available Backups (${KIMI_BACKUP_ROOT})"
    list_backups || true
    exit 0
fi

require_root "$@"
detect_distro
detect_boot_mode
detect_grub_env

# Select target backup
TARGET_DIR=""
if [[ -n "$BACKUP_ID" ]]; then
    [[ "$BACKUP_ID" != *"/"* && "$BACKUP_ID" != *".."* ]] || die "Invalid backup ID: ${BACKUP_ID}"
    TARGET_DIR="${KIMI_BACKUP_ROOT}/${BACKUP_ID}"
elif [[ "$USE_LATEST" -eq 1 ]]; then
    [[ -d "$KIMI_BACKUP_ROOT" ]] || die "No backups exist in ${KIMI_BACKUP_ROOT}."
    TARGET_DIR="$(find "$KIMI_BACKUP_ROOT" -mindepth 1 -maxdepth 1 -type d | sort -r | head -n 1 || true)"
else
    log_header "Available Backups"
    list_backups || exit 1
    die "Specify --latest or --id <BACKUP_ID> to restore." 1
fi

[[ -n "$TARGET_DIR" && -d "$TARGET_DIR" ]] || die "Backup not found: ${TARGET_DIR}"
[[ -f "${TARGET_DIR}/default-grub" ]] || die "Backup is incomplete (missing default-grub): ${TARGET_DIR}"

# Verify integrity checksums before restoring
log_header "Verifying Backup Integrity"
if [[ -f "${TARGET_DIR}/SHA256SUMS" ]]; then
    if (cd "$TARGET_DIR" && sha256sum -c SHA256SUMS >/dev/null 2>&1); then
        log_ok "SHA-256 checksums verified."
    else
        die "Backup checksum verification FAILED for ${TARGET_DIR}. Refusing to restore corrupted files."
    fi
else
    log_warn "SHA256SUMS missing in ${TARGET_DIR}; proceeding cautiously."
fi

log_header "Restore Plan"
printf "  %-22s %s\n" "Backup ID:" "$(basename "$TARGET_DIR")"
printf "  %-22s %s\n" "Restore Target:" "$KIMI_DEFAULT_GRUB_FILE"
printf "  %-22s %s\n" "Regenerate Command:" "${GRUB_MKCONFIG_DESC:-MISSING}"
log_info "Note: grub.cfg will be regenerated safely (never overwritten from snapshot)."

if [[ "$ASSUME_YES" -eq 0 && -t 0 ]]; then
    printf "\n"
    read -r -p "Restore ${KIMI_DEFAULT_GRUB_FILE} from $(basename "$TARGET_DIR") and regenerate grub.cfg? [Y/n] " reply
    case "${reply:-Y}" in
        [Yy]|[Yy][Ee][Ss]|"") ;;
        *)
            log_info "Restore cancelled. No files were modified."
            exit 0
            ;;
    esac
fi

# Save a safety snapshot of current state before overwriting
safety_dir="$(create_backup "pre-restore")"
log_ok "Saved current state to: ${safety_dir}"

# Restore /etc/default/grub atomically
tmp="$(mktemp "${KIMI_DEFAULT_GRUB_FILE}.restore.XXXXXX")"
cp -a "${TARGET_DIR}/default-grub" "$tmp"
mv -f "$tmp" "$KIMI_DEFAULT_GRUB_FILE"
log_ok "Restored ${KIMI_DEFAULT_GRUB_FILE} from $(basename "$TARGET_DIR")"

# Regenerate grub.cfg
if ! run_grub_mkconfig; then
    log_error "GRUB regeneration failed! Reverting ${KIMI_DEFAULT_GRUB_FILE} from ${safety_dir}..."
    cp -a "${safety_dir}/default-grub" "$KIMI_DEFAULT_GRUB_FILE"
    die "Restore aborted safely. Manual intervention may be needed." 1
fi

log_header "Restore Complete"
log_ok "Successfully restored GRUB configuration from $(basename "$TARGET_DIR")."
