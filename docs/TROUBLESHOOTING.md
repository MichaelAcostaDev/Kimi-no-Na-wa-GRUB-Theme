# Troubleshooting & Recovery

## 1. GRUB Still Shows a Plain Text Menu

1. Run `./scripts/check-system.sh` and inspect `GRUB_TERMINAL_OUTPUT` and `GRUB_THEME`.
2. Ensure `/etc/default/grub` does **not** set `GRUB_TERMINAL=console` or `GRUB_TERMINAL_OUTPUT=console`. Graphical themes require `gfxterm`.
3. Confirm your generated `grub.cfg` actually contains the theme:
   ```bash
   sudo grep -E "insmod gfxmenu|insmod png|kimi-no-na-wa/theme.txt" /boot/grub*/grub.cfg
   ```
4. If empty, ensure `theme.txt`, `background.png`, and `*.pf2` are all directly inside `<grub-dir>/themes/kimi-no-na-wa/` and re-run your distro's `mkconfig` command.

## 2. Boot Menu Does Not Appear (Boots Straight Into OS)

Common on **Ubuntu** and **Linux Mint**, where defaults often set `GRUB_TIMEOUT_STYLE=hidden` or `GRUB_TIMEOUT=0`.

- Hold `Shift` (BIOS) or tap `Esc` (UEFI) right after powering on to show the menu once.
- To always display the theme, edit `/etc/default/grub`:
  ```text
  GRUB_TIMEOUT_STYLE=menu
  GRUB_TIMEOUT=10
  ```
  Then regenerate `grub.cfg` (`sudo update-grub` or `sudo grub-mkconfig -o ...`).

## 3. Fonts Look Different or Generic

- **Secure Boot enabled:** Some UEFI Secure Boot builds block external `.pf2` fonts and fall back to built-in `unicode.pf2`. Check `./scripts/check-system.sh` for Secure Boot status.
- **Missing `loadfont` lines:** Confirm `*.pf2` files live directly in `/boot/grub*/themes/kimi-no-na-wa/` (not nested in a `fonts/` subfolder) because `/etc/grub.d/00_header` only scans `"$themedir"/*.pf2` and `"$themedir"/f/*.pf2`.

## 4. Installer Says It Cannot Convert Images

The production installer needs ImageMagick (`magick`, or `convert` + `identify`). It will not install packages for you.

```bash
# Arch / Manjaro
sudo pacman -S imagemagick
# Debian / Ubuntu / Mint
sudo apt install imagemagick
# Fedora
sudo dnf install ImageMagick
```

Then re-run `sudo ./scripts/install.sh`. Originals in `theme/elements/Themes/` are never overwritten; failed conversions leave them in place.

If no images are listed, confirm files are directly in `theme/elements/Themes/` (not a nested folder) and use `.jpg`, `.jpeg`, `.png`, or `.webp`. The installer never substitutes the fallback automatically; confirm it interactively or use `--background fallback` in a non-interactive invocation.

## 5. Background Appears Black or Stretched

- **Wrong mode / missing PNG:** Confirm `background.png` exists at the theme root and `insmod png` appears in `grub.cfg`.
- **Resolution mismatch:** Try `sudo ./scripts/install.sh --set-gfxmode 1920x1080` (or `1280x720` for older displays).
- **Check available firmware modes:** Press `c` at the GRUB menu and run:
  ```text
  videoinfo
  ```
  Pick one of the listed modes for `GRUB_GFXMODE`.

## 6. Missing Icon for a Custom OS Entry

GRUB selects icons automatically from `<theme-dir>/icons/<class>.png` matching the `--class` flags on each `menuentry` in `grub.cfg`.

Check what classes your entry uses:
```bash
sudo grep -E "^menuentry " /boot/grub*/grub.cfg
```
Add a matching 48×48 PNG file to `theme/icons/<class>.png` (avoid symlinks for FAT32 compatibility) and re-run `sudo ./scripts/install.sh --yes`.

## 7. Windows Boot Manager Disappeared

This theme does **not** touch `os-prober` or boot entries. If Windows disappeared after running `grub-mkconfig`:
- Recent GRUB versions disable `os-prober` by default. Check `/etc/default/grub` for:
  ```text
  GRUB_DISABLE_OS_PROBER=false
  ```
- Confirm `os-prober` is installed and regenerate `grub.cfg`.

## 8. Restoring From Backup

List all available backups created by this project:
```bash
./scripts/restore.sh --list
```
Restore a specific verified backup (regenerates `grub.cfg` safely):
```bash
sudo ./scripts/restore.sh --id <BACKUP_ID>
```
If your backup fails SHA-256 verification, `restore.sh` refuses to apply it. Inspect the backup directory manually before making any changes.

## 9. Emergency Recovery (System Fails to Render Menu)

At boot, you can always bypass graphical themes temporarily:
1. Press `c` at the GRUB screen (or `Esc` during countdown) to open the command line.
2. Run `terminal_output console` to return to plain text mode, or boot normally by selecting your OS entry and pressing `Enter`.
3. Once booted into Linux, run:
   ```bash
   sudo ./scripts/uninstall.sh
   ```
   If the repository is unavailable, edit `/etc/default/grub`, remove or revert the `GRUB_THEME=` line, and regenerate `grub.cfg` (`sudo update-grub`, `sudo grub-mkconfig -o /boot/grub/grub.cfg`, or `sudo grub2-mkconfig -o /boot/grub2/grub.cfg`).
