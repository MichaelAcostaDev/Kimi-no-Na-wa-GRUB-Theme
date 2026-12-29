# Compatibility, Secure Boot & Testing

## Distribution Matrix

| Distribution | GRUB Directory | Config File | Config Generator | Notes |
|---|---|---|---|---|
| **Arch Linux** | `/boot/grub` | `/boot/grub/grub.cfg` | `grub-mkconfig -o /boot/grub/grub.cfg` | Works cleanly on UEFI & BIOS |
| **Manjaro / EndeavourOS** | `/boot/grub` | `/boot/grub/grub.cfg` | `grub-mkconfig -o /boot/grub/grub.cfg` | Preserves custom kernels & snapshots |
| **Debian** | `/boot/grub` | `/boot/grub/grub.cfg` | `update-grub` | Check Secure Boot font behavior below |
| **Ubuntu / Pop!_OS** | `/boot/grub` | `/boot/grub/grub.cfg` | `update-grub` | May default to `GRUB_TIMEOUT_STYLE=hidden` |
| **Linux Mint** | `/boot/grub` | `/boot/grub/grub.cfg` | `update-grub` | May default to `GRUB_TIMEOUT_STYLE=hidden` |
| **Fedora** | `/boot/grub2` | `/boot/grub2/grub.cfg` | `grub2-mkconfig -o /boot/grub2/grub.cfg` | EFI stub wrapper detected automatically |
| **openSUSE** | `/boot/grub2` | `/boot/grub2/grub.cfg` | `grub2-mkconfig -o /boot/grub2/grub.cfg` | Btrfs snapshot entries preserved |

> **Detection policy:** Scripts probe the actual filesystem (`/boot/grub2` vs. `/boot/grub`, existing `grub.cfg`, stub wrappers, available generator commands, and `.mod` directories) rather than relying solely on `/etc/os-release`.

## UEFI vs. BIOS Legacy

- **UEFI (GOP):** High-resolution graphics (`1920x1080`, `2560x1440`, `1280x720`) generally work out of the box when `GRUB_GFXMODE=1920x1080,auto`.
- **BIOS Legacy (VESA/VBE):** Some older firmware only exposes lower VESA modes (e.g., `1280x1024`, `1024x768`, `800x600`). Setting `GRUB_GFXMODE=1920x1080,1280x720,1024x768,auto` provides graceful fallback.
- **Note on `crop` scaling:** On 4:3 or 16:10 panels, `desktop-image-scale-method: "crop"` preserves aspect ratio without stretching; the centered crop keeps both the dark menu column and the right-hand comet balanced.

## Secure Boot Limitations

When UEFI **Secure Boot** is enabled (common on Debian, Ubuntu, and Fedora with Shim lockdown):

- GRUB's `loadfont` command may be restricted or refuse unsigned external `.pf2` font files depending on your distribution's GRUB patches.
- If custom fonts are blocked, GRUB still boots normally and displays the background, layout, and entries, but falls back to its built-in `unicode.pf2` font (metrics and spacing may differ slightly).
- **This project never disables Secure Boot** and never alters EFI signatures.
- Users wishing to investigate signed/embedded fonts under Secure Boot should consult their distribution's documentation or the Arch Wiki GRUB Secure Boot guide.

## Supported Resolutions & Aspect Ratios

| Resolution | Aspect Ratio | Included Variant | Notes |
|---|---|---|---|
| `1280x720` | 16:9 | Generated at install time | Pass `--resolution 1280x720` for lighter `/boot` usage |
| `1366x768` | ~16:9 | Uses the selected processed PNG | Clean proportional crop |
| `1600x900` | 16:9 | Uses the selected processed PNG | Clean proportional fit |
| `1920x1080` | 16:9 | Generated at install time (default) | Primary reference design resolution |
| `2560x1440` | 16:9 | Generated at install time | Pass `--resolution 2560x1440` |
| `3840x2160` | 16:9 | Uses `2560x1440` or `1920x1080` | Bitmap `.pf2` fonts appear smaller at native 4K; `1920x1080` `GRUB_GFXMODE` is recommended for readability |

## Testing & Verification Status

### Verified automatically in this repository (`tests/validate.py`)
- `theme.txt` grammar, valid global & component properties, strict integer percentage dimensions matching GRUB's `theme_loader.c`.
- All 64 9-slice element PNGs, `header.png`, opaque RGB `background.png` (`color_type=2`), and 25 icon PNGs (zero symlinks).
- Binary PFF2 `NAME` headers matching every font referenced in `theme.txt`.
- Bash syntax checks (`bash -n`) across all shell scripts.
- Image library discovery, JPEG/WebP→opaque RGB PNG conversion, numbered background selection, and mock-root install that does not copy original stills into `/boot`.
- Isolated mock-root end-to-end tests covering Arch (`/boot/grub`), Ubuntu (`/boot/grub`), and Fedora (`/boot/grub2` + EFI stub wrapper): preflight, dry-run, install, idempotent re-install, unrelated edit preservation, uninstall, backup creation, restore, and corrupted SHA-256 refusal.
- Public visual layout renders (`previews/preview.png`, `preview-1280x720.png`, `preview-long-names.png`, plus Tokyo/Sky/fallback variants) are Cairo mockups. They are useful for quick comparison but do not reproduce GRUB's PFF2 font rasterization, menu widget rendering, or live countdown exactly.
- The repository includes an earlier low-resolution framebuffer smoke capture at `previews/real-grub-qemu.png`; each CI smoke run now uploads a current 1280×720 GRUB framebuffer and countdown GIF.

### Live VM Testing (Optional, Recommended Before Reboot)
A real GRUB framebuffer screenshot requires the optional QEMU/grub-mkrescue environment; static Cairo previews are not exact. The GitHub Actions workflow includes an optional `grub-smoke` job that boots the production theme in headless QEMU and uploads a real framebuffer capture and countdown GIF. For the exact current theme and a chosen photo, run:

```bash
# Example on Arch Linux:
# sudo pacman -S grub qemu-desktop xorriso mtools socat imagemagick
./scripts/preview-grub.sh --preset tokyo --resolution 1280x720 --terminal
./scripts/preview-grub.sh --preset sky --background path/to/still.jpg \
  --resolution 1280x720 --animation /tmp/kimi-countdown.gif
```

The script captures the GRUB framebuffer at its selected resolution and refuses to present a QEMU fallback mode as an exact-size preview.
