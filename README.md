# Kimi no Na wa — A Cinematic GRUB 2 Theme

A minimalist GRUB 2 theme for Linux, built around authorized stills from *Your Name (Kimi no Na wa)*. The menu is compact and cinematic, with native GRUB fonts, icons, countdown, and progress bar rendering.

![Actual GRUB framebuffer preview](previews/preview.png)

## Requirements

- Linux with GRUB 2
- Root access for installation
- ImageMagick (`magick`, or `convert` + `identify`)
- Bash 4 or newer

For sharper terminal photo previews, install `chafa`; Kitty, Sixel, and iTerm2 terminals use their native inline-image protocols when supported. Without a graphics protocol or image renderer, the picker falls back to a lower-resolution ANSI preview.

Optional tools for an exact QEMU preview: `grub-mkrescue`, QEMU, xorriso, mtools, and socat.

## Installation

```bash
git clone https://github.com/MichaelAcostaDev/Kimi-no-Na-wa-GRUB-Theme.git
cd Kimi-no-Na-wa-GRUB-Theme
sudo ./scripts/install.sh
```

Place personal JPEG, PNG, or WebP photographs in:

```text
theme/elements/Themes/
```

The installer detects the photographs, converts a copy to an opaque 16:9 PNG, asks you to choose a still, backs up GRUB settings, and regenerates `grub.cfg`. Original photographs are never modified.

Non-interactive install:

```bash
sudo ./scripts/install.sh --yes --background 2
sudo ./scripts/install.sh --yes --background "photo name.jpg"
sudo ./scripts/install.sh --yes --background fallback
```

## Preview

Preview the real GRUB menu in QEMU:

```bash
./scripts/preview-grub.sh --preset tokyo \
  --background theme/elements/Themes/yourname-animationscreencaps.com-116.jpg \
  --resolution 1280x720 --terminal
```

Generate a native countdown animation:

```bash
./scripts/preview-grub.sh --preset sky --resolution 1280x720 \
  --animation /tmp/kimi-countdown.gif
```

The QEMU framebuffer is the source of truth. The public PNG and countdown GIF are generated from GRUB itself, not from a separate static mockup.

## Uninstallation

```bash
sudo ./scripts/uninstall.sh
sudo ./scripts/restore.sh --latest
```

## Supported distributions

Debian, Ubuntu, Linux Mint, Arch, Manjaro, Fedora, openSUSE, and other GRUB 2 distributions are supported. UEFI and BIOS layouts are detected without disabling Secure Boot. See [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

## Documentation

- [Installation and configuration](docs/INSTALLATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Compatibility and Secure Boot](docs/COMPATIBILITY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Asset sources and licensing](docs/ASSET_SOURCES.md)

## License and image attribution

Code, scripts, UI assets, and the fallback slate are MIT licensed. Bundled stills are distributed under separate authorization and are not covered by the MIT license. *Your Name* remains ©2016 「君の名は。」製作委員会. This is an unofficial non-commercial community theme.
