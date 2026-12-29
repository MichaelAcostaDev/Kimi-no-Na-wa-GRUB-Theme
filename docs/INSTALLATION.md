# Installation Guide

## Automated Installation (Recommended)

```bash
git clone https://github.com/USERNAME/kimi-no-na-wa-grub.git
cd kimi-no-na-wa-grub

# 1. Run non-destructive system checks
./scripts/check-system.sh

# 2. Preview planned changes without modifying anything
./scripts/install.sh --dry-run

# 3. Install safely with automatic backup
sudo ./scripts/install.sh
```

### Installer Options

| Flag | Description |
|---|---|
| `--scene NAME` | Scene to install: `auto` (default), `fallback`, `tokyo`, `sky`, or `comet` |
| `--resolution WxH` | Target variant for local scenes: `1280x720`, `1920x1080` (default), or `2560x1440` |
| `--set-gfxmode WxH` | Safely update `GRUB_GFXMODE="<WxH>,auto"` in `/etc/default/grub` |
| `--dry-run` | Print all planned actions without modifying any files |
| `-y`, `--yes` | Skip interactive confirmation prompt |
| `-h`, `--help` | Show usage summary |

### Using Authentic Local *Your Name* Stills

Before installing `--scene tokyo`, `--scene sky`, or `--scene comet`, import your own legally obtained frame into gitignored `local-assets/`:

```bash
./scripts/import-scene.py local-assets/tokyo/shinjuku-dusk.png --scene tokyo --scrim subtle
sudo ./scripts/install.sh --scene tokyo
```

See [local-assets/README.md](../local-assets/README.md) and [docs/ASSET_SOURCES.md](ASSET_SOURCES.md) for details.

### What the Installer Does (and Does Not Do)

**Does:**
- Verifies root privileges, GRUB binary, graphical modules (`gfxmenu`, `gfxterm`, `png`, `font`), and `/boot` disk space.
- Creates a timestamped SHA-256 verified backup under `/var/backups/kimi-no-na-wa-grub/`.
- Copies runtime theme assets (`theme.txt`, `background.png`, `*.pf2`, `elements/`, `icons/`) into `<grub-dir>/themes/kimi-no-na-wa/`.
- Updates only `GRUB_THEME` (and optionally `GRUB_GFXMODE`) atomically in `/etc/default/grub`.
- Regenerates `grub.cfg` via your distro's native command and verifies the output references `kimi-no-na-wa/theme.txt`, `insmod gfxmenu`, `insmod png`, and custom `.pf2` fonts.

**Never does:**
- Never overwrites `grub.cfg` directly from a copy.
- Never fabricates or deletes boot entries.
- Never modifies partition tables, EFI partitions, or Secure Boot state.
- Never reinstalls the GRUB bootloader itself.

---

## Manual Installation

If you prefer performing each step yourself:

1. **Create the GRUB themes directory:**
   - Debian / Ubuntu / Mint / Arch / Manjaro:
     ```bash
     sudo mkdir -p /boot/grub/themes/kimi-no-na-wa
     ```
   - Fedora / openSUSE / RHEL-derivatives:
     ```bash
     sudo mkdir -p /boot/grub2/themes/kimi-no-na-wa
     ```

2. **Copy only runtime files** (keep `*.pf2` and `background.png` directly inside the theme root so `00_header` auto-loads them):
   ```bash
   DEST=/boot/grub/themes/kimi-no-na-wa   # adjust to /boot/grub2 on Fedora/openSUSE
   sudo cp -r theme/theme.txt theme/background.png theme/*.pf2 theme/elements theme/icons "$DEST/"
   sudo find "$DEST" -type d -exec chmod 755 {} +
   sudo find "$DEST" -type f -exec chmod 644 {} +
   ```

3. **Back up and edit `/etc/default/grub`:**
   ```bash
   sudo cp -a /etc/default/grub /etc/default/grub.bak
   sudoedit /etc/default/grub
   ```
   Set:
   ```text
   GRUB_THEME="/boot/grub/themes/kimi-no-na-wa/theme.txt"
   GRUB_GFXMODE=1920x1080,auto
   ```
   On Ubuntu / Linux Mint, if the menu stays hidden during boot, also verify:
   ```text
   GRUB_TIMEOUT_STYLE=menu
   GRUB_TIMEOUT=10
   ```

4. **Regenerate `grub.cfg`:**
   - Debian / Ubuntu / Linux Mint:
     ```bash
     sudo update-grub
     ```
   - Arch Linux / Manjaro / EndeavourOS:
     ```bash
     sudo grub-mkconfig -o /boot/grub/grub.cfg
     ```
   - Fedora / openSUSE:
     ```bash
     sudo grub2-mkconfig -o /boot/grub2/grub.cfg
     ```

---

## Uninstallation

```bash
sudo ./scripts/uninstall.sh
```

Removes only `/boot/grub*/themes/kimi-no-na-wa/`, restores your previous `GRUB_THEME` setting (preserving unrelated edits made since installation), and regenerates `grub.cfg`.

To inspect or restore an earlier backup:

```bash
./scripts/restore.sh --list
sudo ./scripts/restore.sh --id <BACKUP_ID>
```
