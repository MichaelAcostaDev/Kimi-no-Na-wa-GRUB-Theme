#!/usr/bin/env bash
# Non-destructive system diagnostics for Kimi no Na wa GRUB theme.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

usage() {
    cat <<EOF
Usage: $(basename "$0")

Run non-destructive preflight checks for the Kimi no Na wa GRUB theme.
Does not require root privileges and does not modify any system files.
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
    usage
    exit 0
fi

detect_distro
detect_boot_mode
detect_grub_env

WARNINGS=0
FAILURES=0

log_header "Kimi no Na wa GRUB Theme — System Check (v${KIMI_VERSION})"
printf "  %-22s %s (%s)\n" "Distribution:" "$DISTRO_NAME" "$DISTRO_ID"
printf "  %-22s %s\n" "Boot Mode:" "$BOOT_MODE"
printf "  %-22s %s\n" "Secure Boot:" "$SECURE_BOOT"
printf "  %-22s %s\n" "GRUB Version:" "$GRUB_VERSION_STR"
printf "  %-22s %s\n" "GRUB Directory:" "$GRUB_DIR"
printf "  %-22s %s\n" "GRUB Config Path:" "$GRUB_CFG_PATH"
printf "  %-22s %s\n" "Theme Destination:" "$GRUB_THEME_DEST"
printf "  %-22s %s\n" "Config Generator:" "${GRUB_MKCONFIG_DESC:-MISSING}"

log_header "Preflight Checks"

# 1. Config generator
if [[ -n "$GRUB_MKCONFIG_BIN" ]]; then
    log_ok "GRUB configuration generator available: ${GRUB_MKCONFIG_BIN}"
else
    log_error "No GRUB config generator found (update-grub, grub-mkconfig, grub2-mkconfig)."
    FAILURES=$((FAILURES + 1))
fi

# 2. GRUB defaults file
if [[ -f "$KIMI_DEFAULT_GRUB_FILE" ]]; then
    log_ok "Found GRUB defaults file: ${KIMI_DEFAULT_GRUB_FILE}"
else
    log_error "Missing GRUB defaults file: ${KIMI_DEFAULT_GRUB_FILE}"
    FAILURES=$((FAILURES + 1))
fi

# 3. EFI stub warning
if [[ "$GRUB_CFG_IS_STUB" == "true" ]]; then
    log_ok "Detected EFI stub wrapper; targeting real config at ${GRUB_CFG_PATH}"
fi

# 4. GRUB graphical modules
mod_status="$(check_grub_modules)"
if [[ "$mod_status" == "ok" ]]; then
    log_ok "Required graphical modules present in ${GRUB_PLATFORM} (gfxmenu, gfxterm, png, font)"
elif [[ "$mod_status" == "unknown" ]]; then
    log_warn "Could not locate GRUB modules directory automatically."
    WARNINGS=$((WARNINGS + 1))
else
    log_error "Missing GRUB modules in ${GRUB_PLATFORM}: ${mod_status#missing:}"
    FAILURES=$((FAILURES + 1))
fi

# 5. Free space check on /boot (or GRUB_DIR parent)
check_dir="$GRUB_DIR"
[[ -d "$check_dir" ]] || check_dir="$(dirname "$check_dir")"
if [[ -d "$check_dir" ]]; then
    avail_kb="$(df -Pk "$check_dir" 2>/dev/null | awk 'NR==2 {print $4}' || echo 0)"
    if [[ "$avail_kb" -ge 10240 ]]; then
        log_ok "Sufficient disk space on ${check_dir}: $((avail_kb / 1024)) MiB free"
    else
        log_warn "Low disk space on ${check_dir}: $((avail_kb / 1024)) MiB free (recommend >= 10 MiB)"
        WARNINGS=$((WARNINGS + 1))
    fi
fi

# 6. Secure Boot advisory
if [[ "$SECURE_BOOT" == "enabled" ]]; then
    log_warn "Secure Boot is ENABLED. Some distributions restrict custom .pf2 fonts under UEFI lockdown."
    log_warn "See docs/COMPATIBILITY.md before installing."
    WARNINGS=$((WARNINGS + 1))
fi

# 7. Inspect current /etc/default/grub settings (if readable)
if [[ -r "$KIMI_DEFAULT_GRUB_FILE" ]]; then
    cur_theme="$(get_grub_default_key "GRUB_THEME")"
    cur_gfxmode="$(get_grub_default_key "GRUB_GFXMODE")"
    cur_term="$(get_grub_default_key "GRUB_TERMINAL_OUTPUT")"
    cur_term_legacy="$(get_grub_default_key "GRUB_TERMINAL")"
    cur_style="$(get_grub_default_key "GRUB_TIMEOUT_STYLE")"
    cur_timeout="$(get_grub_default_key "GRUB_TIMEOUT")"

    log_header "Current /etc/default/grub Settings"
    printf "  %-22s %s\n" "GRUB_THEME:" "${cur_theme:-<unset>}"
    printf "  %-22s %s\n" "GRUB_GFXMODE:" "${cur_gfxmode:-<unset / auto>}"
    printf "  %-22s %s\n" "GRUB_TERMINAL_OUTPUT:" "${cur_term:-<unset / gfxterm>}"
    printf "  %-22s %s\n" "GRUB_TIMEOUT_STYLE:" "${cur_style:-<unset / menu>}"
    printf "  %-22s %s\n" "GRUB_TIMEOUT:" "${cur_timeout:-<unset / 5>}"

    if [[ "$cur_term" == *"console"* || "$cur_term_legacy" == *"console"* ]]; then
        log_warn "GRUB terminal is set to 'console'; graphical themes will not render until switched to 'gfxterm'."
        WARNINGS=$((WARNINGS + 1))
    fi
    if [[ "$cur_style" == "hidden" || "$cur_style" == "countdown" ]]; then
        log_warn "GRUB_TIMEOUT_STYLE='${cur_style}' hides the boot menu automatically (press Esc/Shift at boot or set to 'menu')."
        WARNINGS=$((WARNINGS + 1))
    fi
    if [[ "$cur_timeout" == "0" ]]; then
        log_warn "GRUB_TIMEOUT='0' skips showing the menu unless interrupted."
        WARNINGS=$((WARNINGS + 1))
    fi
elif [[ -f "$KIMI_DEFAULT_GRUB_FILE" ]]; then
    log_warn "Cannot read ${KIMI_DEFAULT_GRUB_FILE} without root privileges (re-run with sudo for full config inspection)."
fi

# 8. Validate local theme source
if validate_theme_source "$KIMI_THEME_SRC_DIR" 2>/dev/null; then
    log_ok "Theme assets in ${KIMI_THEME_SRC_DIR} passed structure checks."
else
    log_error "Theme assets validation failed."
    FAILURES=$((FAILURES + 1))
fi

# 9. Report personal stills in theme/elements/Themes/
export KIMI_LIBRARY_DIR
lib_list="$(python3 "$KIMI_PROCESS_PY" --list --library "$KIMI_LIBRARY_DIR" 2>/dev/null || true)"
if [[ -n "$lib_list" ]]; then
    lib_count="$(printf "%s\n" "$lib_list" | grep -c . || true)"
    log_ok "Personal image library: ${lib_count} file(s) in ${KIMI_LIBRARY_DIR}"
    while IFS='|' read -r idx64 path64 name64 preset64 rest64; do
        [[ -n "$idx64" ]] || continue
        idx="$(printf '%s' "$idx64" | base64 -d)"
        name="$(printf '%s' "$name64" | base64 -d)"
        rest="$(printf '%s' "$rest64" | base64 -d)"
        [[ "${rest:-}" == unreadable:* ]] && continue
        printf "  %s) %s\n" "$idx" "$name"
    done <<< "$lib_list"
else
    log_warn "No stills in theme/elements/Themes/; the installer requires explicit fallback confirmation."
    log_warn "Add JPEG, PNG, or WebP files there, then run sudo ./scripts/install.sh"
    WARNINGS=$((WARNINGS + 1))
fi

if python3 "$KIMI_PROCESS_PY" --check-deps >/dev/null 2>&1; then
    log_ok "Image processor available for JPEG/PNG/WebP conversion."
else
    log_warn "No ImageMagick or Pillow found; JPEG/WebP conversion will fail until one is installed."
    python3 "$KIMI_PROCESS_PY" --check-deps --distro-id "$DISTRO_ID" || true
    WARNINGS=$((WARNINGS + 1))
fi

# Summary
log_header "Summary"
if [[ "$FAILURES" -gt 0 ]]; then
    die "System check found ${FAILURES} blocking issue(s) and ${WARNINGS} warning(s)." 1
elif [[ "$WARNINGS" -gt 0 ]]; then
    log_warn "System check passed with ${WARNINGS} advisory warning(s)."
else
    log_ok "System is ready for Kimi no Na wa GRUB theme installation."
fi
