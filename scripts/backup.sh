#!/usr/bin/env bash
# Create a timestamped, checksummed backup of GRUB configuration files.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

REASON="manual"

usage() {
    cat <<EOF
Usage: sudo $(basename "$0") [--reason LABEL]

Creates a timestamped backup of /etc/default/grub and a reference snapshot of
grub.cfg under ${KIMI_BACKUP_ROOT}/.

Options:
  --reason LABEL   Short label appended to the backup directory name (default: manual)
  -h, --help       Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --reason)
            [[ $# -ge 2 ]] || die "--reason requires a label argument."
            REASON="${2//[^a-zA-Z0-9_-]/}"
            [[ -n "$REASON" ]] || REASON="manual"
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

require_root "$@"
detect_distro
detect_boot_mode
detect_grub_env

log_header "Backing Up GRUB Configuration"
backup_path="$(create_backup "$REASON")"
log_ok "Backup created: ${backup_path}"
log_info "Contents: default-grub, metadata.env, SHA256SUMS$( [[ -f "${backup_path}/grub.cfg.snapshot" ]] && printf ", grub.cfg.snapshot" )"
printf "%s\n" "$backup_path"
