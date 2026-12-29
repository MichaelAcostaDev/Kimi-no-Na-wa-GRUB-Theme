# Architecture & Technical Analysis

This document records the research performed **before** implementing the Kimi no Na wa GRUB theme, analyzing the reference repository (`Jacksaur/Gorgeous-GRUB`), GNU GRUB 2.16 internals, and the architectural decisions that shaped this project.

## 1. Analysis of Reference Repository (`Jacksaur/Gorgeous-GRUB`)

Inspection of [Jacksaur/Gorgeous-GRUB](https://github.com/Jacksaur/Gorgeous-GRUB) (`README.md`, `Installation.md`, repository tree) showed:

- **Nature of the repo:** `Gorgeous-GRUB` is a **curated gallery/index** (`README.md`, `Installation.md`, `Contributing.md`, `Images/`), not a reusable theme codebase or installer framework.
- **Key conventions adopted as inspiration:**
  - Avoid recommending or relying on *GRUB Customizer*, which rewrites `/etc/grub.d/` and complicates clean maintenance and rollbacks.
  - Surface **Secure Boot** warnings prominently — external `.pf2` fonts can be blocked or ignored under UEFI lockdown.
  - Respect **cross-distribution paths** (`/boot/grub/themes` + `update-grub` vs. `/boot/grub2/themes` + `grub2-mkconfig`).
  - Point to `grub2-theme-preview` for safe non-reboot VM validation.
- **Independent design:** Rather than copying any theme from the gallery, this project implements its own asset pipeline, modular Bash library, manifest-tracked uninstall/recovery system, and automated test suite.

## 2. Critical GNU GRUB 2 Findings

Checking both the [GNU GRUB 2.16 Theme File Format manual](https://www.gnu.org/software/grub/manual/grub/html_node/Theme-file-format.html) and the actual installed `/etc/grub.d/00_header` and upstream `grub-core/gfxmenu/theme_loader.c` revealed three non-obvious constraints that directly governed our directory structure:

### A. `00_header` auto-loading only scans the theme root
In GRUB's `/etc/grub.d/00_header`:
```sh
themedir="`dirname "$GRUB_THEME"`"
for x in "$themedir"/*.pf2 "$themedir"/f/*.pf2; do
    if [ -f "$x" ]; then
        cat << EOF
loadfont (\$root)`make_system_path_relative_to_its_root $x`
EOF
    fi
done
if [ x"`echo "$themedir"/*.png`" != x"$themedir/*.png" ]; then
    cat << EOF
insmod png
EOF
fi
```
**Consequence:** Storing `.pf2` fonts solely under `theme/fonts/` or PNGs solely under `theme/backgrounds/` would cause `grub-mkconfig` to omit `loadfont` and `insmod png`, silently breaking fonts and backgrounds on real boots.

**Our decision:** Place `background.png` and all `*.pf2` files directly in `theme/` root, keep styled-box slices in `theme/elements/`, and keep OS icons in `theme/icons/` (the hardcoded directory GRUB expects for `--class` matching). This makes `theme/` directly consumable by `grub-mkconfig`, `grub2-theme-preview`, and manual copies. Resolution variants are generated copies, not separate committed assets.

### B. `theme_loader.c` requires integer percentages
GRUB's geometry parser handles `p%`, `x`, and `p%+x` / `p%-x` using integer arithmetic (`grub_signed_to_fixed(num)`). Floating-point percentages such as `6.5%` are invalid.

**Our decision:** Use strictly integer percentages and pixel offsets across `theme/theme.txt` (`left = 7%`, `top = 9%`, `width = 36%`, `height = 12%`, `left = 7%+2`, `width = 40%-4`), enforced automatically by `tests/validate.py`.

### C. Fedora 34+ EFI wrapper stubs
On modern Fedora/RHEL UEFI systems, `/boot/efi/EFI/fedora/grub.cfg` is a tiny stub containing `search --no-floppy` and `configfile $prefix/grub.cfg` pointing to `/boot/grub2/grub.cfg`. Overwriting that stub breaks booting.

**Our decision:** `detect_grub_env()` in `scripts/lib/common.sh` inspects file size and content (`is_grub_cfg_stub`) so it never targets a stub wrapper instead of `/boot/grub2/grub.cfg`.

## 3. GRUB Graphical Environment Limitations

| Area | Technical Reality | Design Mitigation |
|---|---|---|
| Rendering | Software 2D framebuffer (`gfxterm`), no GPU shaders or CSS | Opaque RGB PNG background (`color_type=2`) + tiny compact RGBA slices for fast redraws |
| Animation | No video, GIF, or keyframe support in GRUB itself | The native `__timeout__` bar and label update during boot; `preview-grub.sh --animation` captures those real framebuffer updates for review |
| Color alpha | `theme.txt` colors accept `#RRGGBB`, `#RGB`, `r,g,b`, or SVG names (no `#RRGGBBAA`) | Glass translucency and accent glow are pre-rendered in `elements/*.png` RGBA slices |
| Fonts | Fixed-pixel PFF2 bitmaps; no TTF/OTF runtime loading; no fallback chain | Converted via `grub-mkfont` with Latin-1/Extended-A ranges; exact `NAME` header matching; pure ASCII + middot keymap hint |
| Icons | Matched solely by `menuentry --class <token>` inside `icons/` | 25 real PNG copies (zero symlinks for FAT32/ESP safety) covering major distros, Windows, UEFI, recovery, memtest |
| Responsive layout | No media queries; bitmap fonts stay fixed px | Integer percentage layout + `desktop-image-scale-method: "crop"` + pre-rendered `1280x720`, `1920x1080`, `2560x1440` variants |

## 4. Script Architecture & Safety Guarantees

- **Single shared library:** `scripts/lib/common.sh` centralizes logging, OS/boot-mode/Secure Boot detection, GRUB path & module probing, safe atomic key edits, SHA-256 checksums, and manifest parsing (without `source`/`eval` of untrusted data).
- **Image library:** `theme/elements/Themes/` contains the specifically authorized bundled stills plus the optional drop folder for additional user images. `scripts/lib/photo-picker.sh` displays cover-cropped, terminal-width-aware thumbnails using the install crop gravity; `scripts/process-background.sh` discovers JPEG/PNG/WebP files and cover-crops the chosen still using ImageMagick. `install.sh` copies only the opaque RGB PNG to the GRUB theme and never copies the source library into `/boot`. The install, image selection, conversion, and advanced scene-import flows are Bash; Python/Cairo generates design mockups, while `scripts/preview-grub.sh` boots the actual theme in QEMU for exact framebuffer review.
- **Idempotency & surgical rollback:** `install.sh` saves a timestamped backup *before* touching anything, stages files atomically, verifies the generated `grub.cfg`, records the pre-install `GRUB_THEME` in `/var/lib/kimi-no-na-wa-grub/install-manifest.env`, and automatically rolls back if `mkconfig` fails.
- **Testable without root:** `KIMI_ROOT_PREFIX` and `KIMI_MOCK_MKCONFIG` let `tests/validate.py` execute real install, idempotent re-install, uninstall, and corrupted-backup refusal scenarios against simulated Arch, Ubuntu, and Fedora trees.
