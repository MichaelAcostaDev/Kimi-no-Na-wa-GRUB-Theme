#!/usr/bin/env bash
# Shared library for Kimi no Na wa GRUB theme scripts.
# Source this file; do not execute directly.

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    echo "This file is a library and must be sourced." >&2
    exit 1
fi

set -euo pipefail

# Project constants
readonly KIMI_THEME_NAME="kimi-no-na-wa"
readonly KIMI_VERSION="2.1.0"

# Prefix allows isolated mock-root testing without touching the host system.
KIMI_ROOT_PREFIX="${KIMI_ROOT_PREFIX:-}"
KIMI_ROOT_PREFIX="${KIMI_ROOT_PREFIX%/}"

KIMI_STATE_DIR="${KIMI_ROOT_PREFIX}/var/lib/kimi-no-na-wa-grub"
KIMI_MANIFEST_FILE="${KIMI_STATE_DIR}/install-manifest.env"
KIMI_BACKUP_ROOT="${KIMI_ROOT_PREFIX}/var/backups/kimi-no-na-wa-grub"
KIMI_DEFAULT_GRUB_FILE="${KIMI_ROOT_PREFIX}/etc/default/grub"

# Resolve repo root relative to scripts/lib/common.sh
KIMI_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KIMI_SCRIPTS_DIR="$(cd "${KIMI_LIB_DIR}/.." && pwd)"
KIMI_PROJECT_ROOT="$(cd "${KIMI_SCRIPTS_DIR}/.." && pwd)"
KIMI_THEME_SRC_DIR="${KIMI_PROJECT_ROOT}/theme"
KIMI_LIBRARY_DIR="${KIMI_LIBRARY_DIR:-${KIMI_THEME_SRC_DIR}/elements/Themes}"
KIMI_GENERATED_DIR="${KIMI_GENERATED_DIR:-${KIMI_THEME_SRC_DIR}/.generated}"
KIMI_PROCESS_SCRIPT="${KIMI_SCRIPTS_DIR}/process-background.sh"

# ANSI colors (disabled automatically when stdout is not a TTY)
if [[ -t 1 && -z "${NO_COLOR:-}" ]]; then
    C_RESET=$'\033[0m'
    C_BOLD=$'\033[1m'
    C_DIM=$'\033[2m'
    C_INFO=$'\033[38;5;117m'
    C_OK=$'\033[38;5;114m'
    C_WARN=$'\033[38;5;215m'
    C_ERR=$'\033[38;5;204m'
    C_ACCENT=$'\033[38;5;176m'
else
    C_RESET=""
    C_BOLD=""
    C_DIM=""
    C_INFO=""
    C_OK=""
    C_WARN=""
    C_ERR=""
    C_ACCENT=""
fi

log_header() { printf "\n%s%s── %s%s\n" "$C_BOLD" "$C_ACCENT" "$1" "$C_RESET"; }
log_info()   { printf "%s[INFO]%s %s\n" "$C_INFO" "$C_RESET" "$1"; }
log_ok()     { printf "%s[ OK ]%s %s\n" "$C_OK" "$C_RESET" "$1"; }
log_warn()   { printf "%s[WARN]%s %s\n" "$C_WARN" "$C_RESET" "$1" >&2; }
log_error()  { printf "%s[FAIL]%s %s\n" "$C_ERR" "$C_RESET" "$1" >&2; }

die() {
    log_error "$1"
    exit "${2:-1}"
}

require_root() {
    if [[ -n "$KIMI_ROOT_PREFIX" ]]; then
        log_info "Using isolated root prefix: ${KIMI_ROOT_PREFIX} (skipping root UID check)."
        return 0
    fi
    if [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
        die "Root privileges are required. Re-run with: sudo $0 $*" 1
    fi
}

# Global detection variables populated by detect_* functions
DISTRO_ID="unknown"
DISTRO_ID_LIKE=""
DISTRO_NAME="Unknown Linux"
BOOT_MODE="unknown"
SECURE_BOOT="unknown"
GRUB_DIR=""
GRUB_THEMES_BASE=""
GRUB_THEME_DEST=""
GRUB_CFG_PATH=""
GRUB_CFG_IS_STUB="false"
GRUB_MKCONFIG_BIN=""
GRUB_MKCONFIG_DESC=""
GRUB_VERSION_STR="unknown"
GRUB_PLATFORM=""

detect_distro() {
    local os_release="${KIMI_ROOT_PREFIX}/etc/os-release"
    if [[ -f "$os_release" ]]; then
        # Parse safely without sourcing arbitrary shell code
        local line key val
        while IFS= read -r line || [[ -n "$line" ]]; do
            [[ "$line" =~ ^[A-Z_]+= ]] || continue
            key="${line%%=*}"
            val="${line#*=}"
            val="${val#\"}"
            val="${val%\"}"
            val="${val#\'}"
            val="${val%\'}"
            case "$key" in
                ID) DISTRO_ID="${val,,}" ;;
                ID_LIKE) DISTRO_ID_LIKE="${val,,}" ;;
                PRETTY_NAME) DISTRO_NAME="$val" ;;
            esac
        done < "$os_release"
    fi
}

detect_boot_mode() {
    local efi_dir="${KIMI_ROOT_PREFIX}/sys/firmware/efi"
    if [[ -d "$efi_dir" ]]; then
        BOOT_MODE="UEFI"
        if command -v mokutil >/dev/null 2>&1 && [[ -z "$KIMI_ROOT_PREFIX" ]]; then
            local sb_out
            sb_out="$(mokutil --sb-state 2>/dev/null || true)"
            if [[ "$sb_out" == *"SecureBoot enabled"* ]]; then
                SECURE_BOOT="enabled"
            elif [[ "$sb_out" == *"SecureBoot disabled"* ]]; then
                SECURE_BOOT="disabled"
            else
                SECURE_BOOT="unknown"
            fi
        else
            # Fallback: inspect SecureBoot efivar last byte if readable
            local sb_var
            sb_var="$(find "${efi_dir}/efivars" -maxdepth 1 -name 'SecureBoot-*' 2>/dev/null | head -n 1 || true)"
            if [[ -n "$sb_var" && -r "$sb_var" ]]; then
                local last_byte
                last_byte="$(od -An -t u1 -j 4 -N 1 "$sb_var" 2>/dev/null | tr -d ' ' || true)"
                case "$last_byte" in
                    1) SECURE_BOOT="enabled" ;;
                    0) SECURE_BOOT="disabled" ;;
                    *) SECURE_BOOT="unknown" ;;
                esac
            else
                SECURE_BOOT="unknown"
            fi
        fi
    else
        BOOT_MODE="BIOS Legacy"
        SECURE_BOOT="n/a"
    fi
}

# Detect whether a grub.cfg is a tiny EFI wrapper stub (common on Fedora 34+ / RHEL)
is_grub_cfg_stub() {
    local cfg="$1"
    [[ -f "$cfg" ]] || return 1
    local size
    size="$(wc -c < "$cfg" | tr -d ' ')"
    if [[ "$size" -lt 2048 ]] && grep -qE "configfile|search --no-floppy" "$cfg" 2>/dev/null; then
        return 0
    fi
    return 1
}

detect_grub_env() {
    # 1. Detect GRUB base directory from actual filesystem layout first
    local candidate_dirs=(
        "${KIMI_ROOT_PREFIX}/boot/grub2"
        "${KIMI_ROOT_PREFIX}/boot/grub"
    )
    local dir
    for dir in "${candidate_dirs[@]}"; do
        if [[ -d "$dir" ]]; then
            # Prefer directory that actually contains grub.cfg when both exist
            if [[ -f "${dir}/grub.cfg" ]]; then
                GRUB_DIR="$dir"
                break
            elif [[ -z "$GRUB_DIR" ]]; then
                GRUB_DIR="$dir"
            fi
        fi
    done

    # Fallback heuristic if neither directory exists yet
    if [[ -z "$GRUB_DIR" ]]; then
        case " ${DISTRO_ID} ${DISTRO_ID_LIKE} " in
            *" fedora "*|*" rhel "*|*" centos "*|*" opensuse "*|*" suse "*)
                GRUB_DIR="${KIMI_ROOT_PREFIX}/boot/grub2"
                ;;
            *)
                GRUB_DIR="${KIMI_ROOT_PREFIX}/boot/grub"
                ;;
        esac
    fi

    GRUB_THEMES_BASE="${GRUB_DIR}/themes"
    GRUB_THEME_DEST="${GRUB_THEMES_BASE}/${KIMI_THEME_NAME}"

    # 2. Detect grub.cfg output path (avoid overwriting Fedora's EFI stub!)
    if [[ -f "${GRUB_DIR}/grub.cfg" ]]; then
        GRUB_CFG_PATH="${GRUB_DIR}/grub.cfg"
    else
        # Check common EFI vendor paths only if standard path does not exist
        local efi_cfg
        for efi_cfg in "${KIMI_ROOT_PREFIX}"/boot/efi/EFI/*/grub.cfg; do
            [[ -f "$efi_cfg" ]] || continue
            if is_grub_cfg_stub "$efi_cfg"; then
                GRUB_CFG_IS_STUB="true"
                # On stub-based distros, real config lives in /boot/grub2/grub.cfg
                GRUB_CFG_PATH="${GRUB_DIR}/grub.cfg"
                break
            else
                GRUB_CFG_PATH="$efi_cfg"
                break
            fi
        done
        if [[ -z "$GRUB_CFG_PATH" ]]; then
            GRUB_CFG_PATH="${GRUB_DIR}/grub.cfg"
        fi
    fi

    # 3. Detect mkconfig command & version
    if [[ -n "$KIMI_ROOT_PREFIX" && -n "${KIMI_MOCK_MKCONFIG:-}" ]]; then
        GRUB_MKCONFIG_BIN="$KIMI_MOCK_MKCONFIG"
        GRUB_MKCONFIG_DESC="${KIMI_MOCK_MKCONFIG} -o ${GRUB_CFG_PATH}"
    elif command -v update-grub >/dev/null 2>&1 && [[ "$GRUB_DIR" == *"/boot/grub" ]]; then
        GRUB_MKCONFIG_BIN="update-grub"
        GRUB_MKCONFIG_DESC="update-grub"
    elif command -v update-grub2 >/dev/null 2>&1 && [[ "$GRUB_DIR" == *"/boot/grub2" ]]; then
        GRUB_MKCONFIG_BIN="update-grub2"
        GRUB_MKCONFIG_DESC="update-grub2"
    elif command -v grub2-mkconfig >/dev/null 2>&1; then
        GRUB_MKCONFIG_BIN="grub2-mkconfig"
        GRUB_MKCONFIG_DESC="grub2-mkconfig -o ${GRUB_CFG_PATH}"
    elif command -v grub-mkconfig >/dev/null 2>&1; then
        GRUB_MKCONFIG_BIN="grub-mkconfig"
        GRUB_MKCONFIG_DESC="grub-mkconfig -o ${GRUB_CFG_PATH}"
    fi

    if command -v grub2-mkconfig >/dev/null 2>&1; then
        GRUB_VERSION_STR="$(grub2-mkconfig --version 2>/dev/null | head -n 1 || echo unknown)"
    elif command -v grub-mkconfig >/dev/null 2>&1; then
        GRUB_VERSION_STR="$(grub-mkconfig --version 2>/dev/null | head -n 1 || echo unknown)"
    fi

    # 4. Detect GRUB platform module directory
    local mod_dir
    for mod_dir in \
        "${GRUB_DIR}/x86_64-efi" \
        "${GRUB_DIR}/i386-pc" \
        "${GRUB_DIR}/arm64-efi" \
        "${KIMI_ROOT_PREFIX}/usr/lib/grub/x86_64-efi" \
        "${KIMI_ROOT_PREFIX}/usr/lib/grub/i386-pc" \
        "${KIMI_ROOT_PREFIX}/usr/lib/grub2/x86_64-efi" \
        "${KIMI_ROOT_PREFIX}/usr/lib/grub2/i386-pc"; do
        if [[ -d "$mod_dir" ]]; then
            GRUB_PLATFORM="$mod_dir"
            break
        fi
    done
}

# Read a single key's unquoted active value from /etc/default/grub (empty if unset/commented)
get_grub_default_key() {
    local key="$1"
    local file="${2:-$KIMI_DEFAULT_GRUB_FILE}"
    [[ -f "$file" ]] || return 0
    local line val=""
    while IFS= read -r line || [[ -n "$line" ]]; do
        if [[ "$line" =~ ^[[:space:]]*${key}=(.*)$ ]]; then
            val="${BASH_REMATCH[1]}"
            # Strip trailing whitespace
            val="${val%"${val##*[![:space:]]}"}"
            # Strip matching surrounding quotes
            if [[ "$val" =~ ^\"(.*)\"$ ]]; then
                val="${BASH_REMATCH[1]}"
            elif [[ "$val" =~ ^\'(.*)\'$ ]]; then
                val="${BASH_REMATCH[1]}"
            fi
        fi
    done < "$file"
    printf "%s" "$val"
}

# Safely update, append, or comment out a key in /etc/default/grub atomically.
# Usage: set_grub_default_key <KEY> <VALUE> [FILE]
#        remove_grub_default_key <KEY> [FILE]
set_grub_default_key() {
    local key="$1"
    local value="$2"
    local file="${3:-$KIMI_DEFAULT_GRUB_FILE}"
    [[ -f "$file" ]] || die "GRUB defaults file not found: ${file}"

    local tmp
    tmp="$(mktemp "${file}.tmp.XXXXXX")"
    local found=0
    local line

    while IFS= read -r line || [[ -n "$line" ]]; do
        if [[ "$line" =~ ^[[:space:]]*${key}= ]]; then
            if [[ "$found" -eq 0 ]]; then
                printf '%s="%s"\n' "$key" "$value" >> "$tmp"
                found=1
            fi
            # Deduplicate any extra active occurrences of the same key
            continue
        elif [[ "$line" =~ ^[[:space:]]*#[[:space:]]*${key}= && "$found" -eq 0 ]]; then
            printf '%s="%s"\n' "$key" "$value" >> "$tmp"
            found=1
            continue
        fi
        printf '%s\n' "$line" >> "$tmp"
    done < "$file"

    if [[ "$found" -eq 0 ]]; then
        printf '\n# Configured by Kimi no Na wa GRUB theme\n%s="%s"\n' "$key" "$value" >> "$tmp"
    fi

    # Preserve original permissions and ownership before atomic move
    chmod --reference="$file" "$tmp" 2>/dev/null || chmod 644 "$tmp"
    chown --reference="$file" "$tmp" 2>/dev/null || true
    mv -f "$tmp" "$file"
}

remove_grub_default_key() {
    local key="$1"
    local file="${2:-$KIMI_DEFAULT_GRUB_FILE}"
    [[ -f "$file" ]] || return 0

    local tmp
    tmp="$(mktemp "${file}.tmp.XXXXXX")"
    local line

    while IFS= read -r line || [[ -n "$line" ]]; do
        if [[ "$line" =~ ^[[:space:]]*${key}= ]]; then
            continue
        fi
        printf '%s\n' "$line" >> "$tmp"
    done < "$file"

    chmod --reference="$file" "$tmp" 2>/dev/null || chmod 644 "$tmp"
    chown --reference="$file" "$tmp" 2>/dev/null || true
    mv -f "$tmp" "$file"
}

# Check required GRUB modules in detected platform directory
check_grub_modules() {
    local required=(gfxmenu gfxterm png font)
    local missing=()
    if [[ -z "$GRUB_PLATFORM" ]]; then
        echo "unknown"
        return 0
    fi
    local mod
    for mod in "${required[@]}"; do
        if [[ ! -f "${GRUB_PLATFORM}/${mod}.mod" ]]; then
            missing+=("$mod")
        fi
    done
    if [[ "${#missing[@]}" -eq 0 ]]; then
        echo "ok"
    else
        echo "missing:${missing[*]}"
    fi
}

# Validate the repository's theme directory before installation
validate_theme_source() {
    local src="${1:-$KIMI_THEME_SRC_DIR}"
    [[ -d "$src" ]] || die "Theme directory not found: ${src}"
    [[ -f "${src}/theme.txt" ]] || die "Missing theme.txt in ${src}"
    [[ -f "${src}/background.png" ]] || die "Missing background.png in ${src}"
    [[ -f "${src}/elements/header.png" ]] || die "Missing elements/header.png in ${src}"
    [[ -d "${src}/icons" ]] || die "Missing icons/ directory in ${src}"

    local pf2_count
    pf2_count="$(find "$src" -maxdepth 1 -name '*.pf2' -type f | wc -l | tr -d ' ')"
    if [[ "$pf2_count" -lt 1 ]]; then
        die "No .pf2 fonts found directly in ${src} (required for GRUB 00_header auto-loadfont)."
    fi

    # Guard against symlinks (often unreadable on FAT32 ESP partitions)
    local sym_count
    sym_count="$(find "$src" -type l | wc -l | tr -d ' ')"
    if [[ "$sym_count" -gt 0 ]]; then
        log_warn "Theme directory contains ${sym_count} symlink(s); FAT32/older GRUB drivers may not follow them."
    fi
}

run_grub_mkconfig() {
    [[ -n "$GRUB_MKCONFIG_BIN" ]] || die "No GRUB config generator (update-grub, grub-mkconfig, grub2-mkconfig) found."
    log_info "Regenerating GRUB configuration via: ${GRUB_MKCONFIG_DESC}"

    case "$GRUB_MKCONFIG_BIN" in
        update-grub|update-grub2)
            "$GRUB_MKCONFIG_BIN"
            ;;
        *)
            "$GRUB_MKCONFIG_BIN" -o "$GRUB_CFG_PATH"
            ;;
    esac
}

# Compute SHA-256 checksums portably
sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        echo "unavailable"
    fi
}

# Create a timestamped, checksummed backup of GRUB configuration files
# Echoes the created backup directory path to stdout (logs go to stderr).
create_backup() {
    local reason="${1:-manual}"
    local ts
    ts="$(date -u +%Y%m%dT%H%M%SZ)"
    local bdir="${KIMI_BACKUP_ROOT}/${ts}-${reason}"
    local suffix=1
    while [[ -e "$bdir" ]]; do
        bdir="${KIMI_BACKUP_ROOT}/${ts}-${reason}-${suffix}"
        suffix=$((suffix + 1))
    done

    mkdir -p "$bdir"
    chmod 700 "$KIMI_BACKUP_ROOT" "$bdir" 2>/dev/null || true

    local checksum_file="${bdir}/SHA256SUMS"
    : > "$checksum_file"

    if [[ -f "$KIMI_DEFAULT_GRUB_FILE" ]]; then
        cp -a "$KIMI_DEFAULT_GRUB_FILE" "${bdir}/default-grub"
        printf "%s  default-grub\n" "$(sha256_of "${bdir}/default-grub")" >> "$checksum_file"
    else
        die "Cannot back up missing file: ${KIMI_DEFAULT_GRUB_FILE}"
    fi

    if [[ -f "$GRUB_CFG_PATH" ]]; then
        cp -a "$GRUB_CFG_PATH" "${bdir}/grub.cfg.snapshot"
        printf "%s  grub.cfg.snapshot\n" "$(sha256_of "${bdir}/grub.cfg.snapshot")" >> "$checksum_file"
    fi

    local prev_theme
    prev_theme="$(get_grub_default_key "GRUB_THEME")"
    local prev_gfxmode
    prev_gfxmode="$(get_grub_default_key "GRUB_GFXMODE")"

    cat > "${bdir}/metadata.env" <<EOF
BACKUP_ID="$(basename "$bdir")"
BACKUP_TIMESTAMP="${ts}"
BACKUP_REASON="${reason}"
DISTRO_ID="${DISTRO_ID}"
DISTRO_NAME="${DISTRO_NAME}"
BOOT_MODE="${BOOT_MODE}"
GRUB_DIR="${GRUB_DIR}"
GRUB_CFG_PATH="${GRUB_CFG_PATH}"
GRUB_DEFAULT_FILE="${KIMI_DEFAULT_GRUB_FILE}"
PREVIOUS_GRUB_THEME="${prev_theme}"
PREVIOUS_GRUB_GFXMODE="${prev_gfxmode}"
EOF

    printf "%s" "$bdir"
}

# Safely read a single quoted KEY="VALUE" from a metadata/manifest env file (no source/eval)
read_env_value() {
    local file="$1"
    local target_key="$2"
    [[ -f "$file" ]] || return 0
    local line key val
    while IFS= read -r line || [[ -n "$line" ]]; do
        [[ "$line" =~ ^[A-Z_][A-Z0-9_]*= ]] || continue
        key="${line%%=*}"
        if [[ "$key" == "$target_key" ]]; then
            val="${line#*=}"
            val="${val#\"}"
            val="${val%\"}"
            printf "%s" "$val"
            return 0
        fi
    done < "$file"
}

# Ensure a path is strictly a kimi-no-na-wa theme folder before recursive removal
assert_safe_theme_path() {
    local path="$1"
    [[ -n "$path" ]] || die "Refusing to remove empty path."
    local base
    base="$(basename "$path")"
    if [[ "$base" != "$KIMI_THEME_NAME" ]]; then
        die "Safety check failed: refusing to remove unexpected directory '${path}'."
    fi
    if [[ "$path" != *"/themes/${KIMI_THEME_NAME}" ]]; then
        die "Safety check failed: path '${path}' is not inside a GRUB themes directory."
    fi
}

# Print the target path relative to the filesystem root (stripping KIMI_ROOT_PREFIX)
strip_root_prefix() {
    local p="$1"
    if [[ -n "$KIMI_ROOT_PREFIX" && "$p" == "${KIMI_ROOT_PREFIX}"* ]]; then
        printf "%s" "${p#"${KIMI_ROOT_PREFIX}"}"
    else
        printf "%s" "$p"
    fi
}
