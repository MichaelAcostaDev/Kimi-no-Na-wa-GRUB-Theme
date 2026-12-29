# Installation Guide

## One-command install (normal path)

```bash
git clone https://github.com/MichaelAcostaDev/Kimi-no-Na-wa-GRUB-Theme.git
cd Kimi-no-Na-wa-GRUB-Theme
# Copy JPEG / PNG / WebP stills into theme/elements/Themes/
sudo ./scripts/install.sh
```

You do **not** need to run system checks, `import-scene.sh`, preview renderers, or hand-edit `theme.txt` first. The installer:

1. Detects the Linux distribution and GRUB paths.
2. Detects UEFI or BIOS when `/sys/firmware/efi` is present.
3. Checks `gfxmenu`, `gfxterm`, `png`, and `font` modules when they can be found.
4. Discovers supported files in `theme/elements/Themes/`.
5. Opens a guided terminal frame picker with color previews when multiple photographs exist. Browse using `n`/`p`, jump by number, then press Enter to confirm; an empty library does not silently install the fallback.
6. Converts a **copy** of the selection to an opaque RGB PNG (originals are never overwritten).
7. Copies runtime assets only (library stills are not copied into `/boot`).
8. Backs up `/etc/default/grub` and a `grub.cfg` snapshot.
9. Sets `GRUB_THEME` atomically.
10. Regenerates configuration with `update-grub`, `grub-mkconfig`, or `grub2-mkconfig`.
11. Verifies the generated config references this theme.
12. Prints the backup id and how to uninstall.

Re-run the same command later to pick a different photograph. If no usable photographs are found, the installer requires explicit confirmation for the fallback in an interactive terminal. In CI or scripts use `--background fallback` to confirm that choice.

### Optional flags

| Flag | Description |
|---|---|
| `--background SPEC` | Image number, filename, or `fallback` |
| `--scene NAME` | Layout: `auto` (default), `tokyo`, `sky`, `comet`, `fallback` |
| `--resolution WxH` | `1280x720`, `1920x1080` (default), `2560x1440` |
| `--set-gfxmode WxH` | Also set `GRUB_GFXMODE="<WxH>,auto"` |
| `--dry-run` | Print the plan without writing |
| `-y`, `--yes` | No prompts (uses image 1, or `--background`) |

The interactive picker shows the photograph using Kitty, Sixel, or iTerm2 inline-image graphics when supported, then Chafa/viu, and finally an ANSI truecolor or 256-color preview. It adapts to terminal size and applies the configured install crop; install `chafa` for a sharper preview in terminals without an inline-image protocol. ANSI is necessarily lower resolution than pixel-based terminal graphics.

### Image conversion dependency

JPEG and WebP must be converted before GRUB can display them. The production Shell pipeline requires ImageMagick (`magick`, or `convert` + `identify`).

It will **not** install packages by itself. If ImageMagick is missing, it prints a distro-specific command, for example:

- Arch / Manjaro: `sudo pacman -S imagemagick`
- Debian / Ubuntu / Mint: `sudo apt install imagemagick`
- Fedora: `sudo dnf install ImageMagick`

Then re-run `sudo ./scripts/install.sh`. Crop, resolution, and optional scrim defaults live in `config/image-processing.conf`.

### Local photographic preview

```bash
./scripts/preview-grub.sh --preset tokyo --resolution 1280x720 --terminal
./scripts/preview-grub.sh --preset sky --background 'favorite scene.jpg' --resolution 1280x720
```

The preview boots the real theme and photographed background in QEMU. It does not modify source images; generated local captures can be stored outside the repository. Add the `--animation` option to capture native countdown frames.

### What the installer never does

- Overwrite your originals in `theme/elements/Themes/`
- Copy copyrighted library stills into Git or to external services
- Overwrite `grub.cfg` from a raw file copy
- Fabricate or delete boot entries
- Change partition tables, EFI variables, or Secure Boot

---

## Advanced / diagnostic commands

These are optional:

```bash
./scripts/check-system.sh
./scripts/install.sh --dry-run
./scripts/import-scene.sh path/to/still.jpg   # extra resolutions / local previews
```

---

## Manual installation

1. Convert a still to an opaque 1920×1080 RGB PNG and save it as `theme/background.png`, **or** run the installer once so it can convert a library image.
2. Create the themes directory (`/boot/grub/themes/kimi-no-na-wa` or `/boot/grub2/themes/kimi-no-na-wa`).
3. Copy `theme.txt`, `background.png`, `*.pf2`, `elements/` (except `Themes/`), and `icons/`.
4. Set `GRUB_THEME="…/kimi-no-na-wa/theme.txt"` in `/etc/default/grub`.
5. Run your distro's `update-grub` / `grub-mkconfig` / `grub2-mkconfig`.

Keep `.pf2` fonts and `background.png` in the theme **root** so `/etc/grub.d/00_header` can emit `loadfont` and `insmod png`.

---

## Uninstallation

```bash
sudo ./scripts/uninstall.sh
./scripts/restore.sh --list
sudo ./scripts/restore.sh --id <BACKUP_ID>
```
