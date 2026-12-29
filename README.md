# Kimi no Na wa — A Cinematic GRUB 2 Theme

A minimalist, native **GRUB 2** bootloader theme designed specifically around the Tokyo cityscapes, twilight (*Katawaredoki*) skies, and celestial atmosphere of Makoto Shinkai's ***Your Name (Kimi no Na wa)*** — with **zero AI-generated substitutes**, strict **copyright hygiene**, scene-aware layout presets, and a complete local workflow for your own authentic film stills.

![Kimi no Na wa GRUB Theme — Minimal Fallback Slate Preview](previews/preview.png)

> **Important honesty note:** Because *Your Name (Kimi no Na wa)* is copyrighted by `©2016「君の名は。」製作委員会` (Toho / CoMix Wave Films / Makoto Shinkai), **no copyrighted film frames or official promotional stills are redistributed in this public repository**. The preview above shows the clean, non-AI deterministic **fallback slate** that makes the repo installable out of the box. Follow [Using Authentic *Your Name* Film Stills Locally](#using-authentic-your-name-film-stills-locally) to import your own Tokyo, sky, and comet frames safely (all excluded by `.gitignore`).

| 1280×720 (`tokyo` Preset Layout) | Long Entry Names & Scrollbar |
|:---:|:---:|
| ![1280x720 Tokyo Preset Preview](previews/preview-1280x720.png) | ![Long Names Preview](previews/preview-long-names.png) |

---

## Visual Direction

- **Let the film stay the protagonist:** Ultra-discreet, whisper-light frosted dark scrim panel, hairline single-stroke *kumihimo* selection indicator, delicate 3px countdown bar, and compact theatrical serif title lockup (`KIMI NO NA WA`).
- **Scene-tuned GRUB 2 presets (`theme/presets/`):**
  - `tokyo.txt` — Lower-left compact menu (`left=6%, top=34%, width=38%`) keeping upper Shinjuku/Shinanomachi skylines and right-hand urban depth completely unobstructed.
  - `sky.txt` — Airy bottom-left menu (`left=6%, top=42%, width=38%`) leaving the vast upper sky, sunlit clouds, and Tiamat comet arc completely open.
  - `fallback.txt` — Balanced default layout for the built-in non-AI twilight slate.
- **No AI substitutes, no fake bootloaders:** 100% native GRUB `gfxmenu` configuration, PFF2 bitmap fonts (`grub-mkfont`), 9-slice Cairo UI PNGs, and 25 minimalist OS/firmware icons (zero symlinks for FAT32/ESP safety).

---

## Using Authentic *Your Name* Film Stills Locally

All folders under `local-assets/` (and `previews/local/`) are **excluded by `.gitignore`** so personal film stills are never accidentally pushed to GitHub.

### 1. Place your legally obtained stills

```text
local-assets/
├── tokyo/    # Shinjuku twilight/nightscape, Shinanomachi footbridge, Yoyogi skyline
├── sky/      # Katawaredoki twilight sky, towering cumulonimbus clouds
└── comet/    # Splitting Tiamat comet across dusk/night sky
```

Recommended: clean `16:9` frames (`1920x1080` or higher) with calm sky or darker detail on the left ~38% where the menu floats. See [docs/ASSET_SOURCES.md](docs/ASSET_SOURCES.md) for verified copyright status and official sources.

### 2. Import, optimize, and preview locally

```bash
# Import a Tokyo scene (produces opaque RGB PNGs + gitignored previews/local/ renders)
./scripts/import-scene.py local-assets/tokyo/shinjuku-dusk.png --scene tokyo --scrim subtle

# Import a sky / Katawaredoki scene
./scripts/import-scene.py local-assets/sky/katawaredoki.png --scene sky --scrim subtle

# Import a comet scene (preserves untouched dark night sky color grading)
./scripts/import-scene.py local-assets/comet/tiamat.png --scene comet --crop right --scrim none
```

### 3. Install with your chosen scene

```bash
./scripts/check-system.sh              # Non-destructive check (reports imported scenes)
./scripts/install.sh --dry-run         # Preview exact plan without modifying files
sudo ./scripts/install.sh --scene tokyo
# Or switch anytime:
sudo ./scripts/install.sh --scene sky
sudo ./scripts/install.sh --scene comet
sudo ./scripts/install.sh --scene fallback
```

> When run with `--scene auto` (the default), `install.sh` automatically selects your first imported local scene (`tokyo` → `sky` → `comet`), or falls back gracefully to the built-in minimal celestial slate with a clear reminder.

---

## Supported Environments

| Family | Distributions | Typical GRUB Dir | Config Generator |
|---|---|---|---|
| Debian | Debian, Ubuntu, Linux Mint, Pop!_OS | `/boot/grub` | `update-grub` / `grub-mkconfig` |
| Arch | Arch Linux, Manjaro, EndeavourOS | `/boot/grub` | `grub-mkconfig -o /boot/grub/grub.cfg` |
| Red Hat | Fedora, RHEL-derivatives | `/boot/grub2` | `grub2-mkconfig -o /boot/grub2/grub.cfg` |
| SUSE | openSUSE Tumbleweed / Leap | `/boot/grub2` | `grub2-mkconfig -o /boot/grub2/grub.cfg` |

Both **UEFI** (including Fedora 34+ EFI stub wrapper protection) and **BIOS Legacy** are supported. See [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) for **Secure Boot** notes and live QEMU testing instructions.

---

## Uninstall & Recovery

```bash
# Surgically remove only this theme and restore your previous GRUB_THEME
sudo ./scripts/uninstall.sh

# List and restore SHA-256 verified backups
./scripts/restore.sh --list
sudo ./scripts/restore.sh --latest
```

All existing boot entries (Linux, Windows Boot Manager, recovery, memtest, UEFI Firmware Settings) and unrelated `/etc/default/grub` settings are always preserved. `grub.cfg` is never overwritten directly from a copy.

---

## Project Structure

```text
kimi-no-na-wa-grub/
├── README.md
├── LICENSE
├── CHANGELOG.md
├── .gitignore                      # Blocks local-assets/ media & previews/local/
├── theme/                          # Directly installable GRUB 2 theme directory
│   ├── theme.txt                   # Default minimal cinema layout
│   ├── background.png              # Non-AI deterministic twilight fallback slate
│   ├── *.pf2                       # PFF2 bitmap fonts in root (00_header auto-load)
│   ├── presets/                    # Scene-tuned layouts: tokyo.txt, sky.txt, fallback.txt
│   ├── elements/                   # 64 minimal 9-slice RGBA UI assets + header lockup
│   └── icons/                      # 25 minimalist OS & firmware icons (no symlinks)
├── local-assets/                   # Gitignored workspace for authentic local film stills
│   ├── README.md
│   ├── tokyo/  sky/  comet/  processed/
├── config/
│   ├── grub-defaults.conf          # Documented reference defaults
│   └── scenes.example.conf         # Example local scene configuration
├── scripts/
│   ├── lib/common.sh               # Shared detection, atomic config, backup & manifest lib
│   ├── check-system.sh             # Preflight diagnostics (incl. local scene detection)
│   ├── import-scene.py             # Local film still optimizer & preview generator
│   ├── install.sh                  # Safe cross-distro installer with --scene presets
│   ├── uninstall.sh                # Manifest-tracked surgical uninstaller
│   ├── backup.sh / restore.sh      # Timestamped SHA-256 backup & restore tools
│   ├── build-assets.py             # Reproducible Cairo UI & fallback slate generator
│   └── render-preview.py           # Preset-aware static GRUB preview renderer
├── docs/
│   ├── ASSET_SOURCES.md            # Verified copyright report, rejected photos & sourcing guide
│   ├── ARCHITECTURE.md             # Gorgeous-GRUB analysis & GRUB 2 internals
│   ├── INSTALLATION.md             # Automated & manual installation guide
│   ├── COMPATIBILITY.md            # Distro matrix, Secure Boot & VM preview instructions
│   └── TROUBLESHOOTING.md          # Diagnostics & emergency recovery
├── tests/
│   └── validate.py                 # Presets, fonts, .gitignore, import & mock-root lifecycle tests
└── previews/                       # Public fallback preview renders (local renders gitignored)
```

---

## Documentation

- [Image Research, Asset Sources & Licensing Report](docs/ASSET_SOURCES.md)
- [Architecture & GRUB Technical Analysis](docs/ARCHITECTURE.md)
- [Installation Guide](docs/INSTALLATION.md)
- [Compatibility, Secure Boot & Testing](docs/COMPATIBILITY.md)
- [Troubleshooting & Recovery](docs/TROUBLESHOOTING.md)

---

## Known Limitations

- **No copyrighted stills included:** Authentic *Your Name* Tokyo and sky frames must be supplied locally via `scripts/import-scene.py` to respect copyright law.
- **No animations or GPU effects:** GRUB uses a static software framebuffer; only `__timeout__` components update once per second.
- **Secure Boot:** UEFI lockdown on some distributions may restrict custom external `.pf2` fonts, falling back to `unicode.pf2`.
- **Live VM testing note:** `qemu-system-x86_64`, `grub2-theme-preview`, `xorriso`, and `mformat` were not installed in this environment. All presets, assets, `.gitignore` rules, `import-scene.py`, and Arch/Ubuntu/Fedora mock-root lifecycles pass `tests/validate.py`. See [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) for live `grub2-theme-preview` commands.

---

## Credits & Licensing

- **Code, scripts, UI assets & fallback slate:** MIT License — see [LICENSE](LICENSE).
- **Typography:** PFF2 bitmaps generated from **Noto Sans**, **Noto Serif**, and **Liberation Mono** (SIL Open Font License 1.1).
- **Architectural inspiration:** [Jacksaur/Gorgeous-GRUB](https://github.com/Jacksaur/Gorgeous-GRUB) and the [GNU GRUB Manual](https://www.gnu.org/software/grub/manual/grub/grub.html).
- **Film rights notice:** *Your Name. (Kimi no Na wa.)* and all film imagery are `©2016「君の名は。」製作委員会` (Toho Co., Ltd. / CoMix Wave Films / Makoto Shinkai). This project is an unofficial, non-commercial community theme and is not affiliated with or endorsed by the rights holders.
