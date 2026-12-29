# Installation Guide

## One-command install (normal path)

```bash
git clone https://github.com/MichaelAcostaDev/Kimi-no-Na-wa-GRUB-Theme.git
cd Kimi-no-Na-wa-GRUB-Theme
# Copy JPEG / PNG / WebP stills into theme/elements/Themes/
sudo ./scripts/install.sh
```

You do **not** need to run system checks, `import-scene.py`, preview renderers, or hand-edit `theme.txt` first. The installer:

1. Detects the Linux distribution and GRUB paths.
2. Detects UEFI or BIOS when `/sys/firmware/efi` is present.
3. Checks `gfxmenu`, `gfxterm`, `png`, and `font` modules when they can be found.
4. Discovers supported files in `theme/elements/Themes/`.
5. Offers a numbered list if more than one photograph exists (one is chosen automatically). An empty library does not silently install the fallback; it requires confirmation.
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

### Image conversion dependency

JPEG and WebP must be converted before GRUB can display them. The installer looks for ImageMagick (`magick` / `convert`), then Pillow.

It will **not** install packages by itself. If both are missing, it prints a distro-specific command, for example:

- Arch / Manjaro: `sudo pacman -S imagemagick`
- Debian / Ubuntu / Mint: `sudo apt install imagemagick`
- Fedora: `sudo dnf install ImageMagick`

Then re-run `sudo ./scripts/install.sh`. Crop, resolution, and optional scrim defaults live in `config/image-processing.conf`.

### Local photographic preview

```bash
python3 scripts/render-preview.py --local
python3 scripts/render-preview.py --local --image 2
python3 scripts/render-preview.py --local --image 'favorite scene.png'
python3 scripts/render-preview.py --local --output-dir /tmp/kimi-previews
```

The preview command discovers the same files in `theme/elements/Themes/`, processes the selected image through the installer conversion pipeline, and writes menu and long-name previews at 1920×1080 and 1280×720 under gitignored `previews/local/`. It does not modify source images; generated local previews are not committed.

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
./scripts/import-scene.py path/to/still.jpg   # extra resolutions / local previews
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
