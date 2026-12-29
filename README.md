# Kimi no Na wa — A Cinematic GRUB 2 Theme

A native **GRUB 2** bootloader theme built around authorized stills from Makoto Shinkai's ***Your Name (Kimi no Na wa)*** — Tokyo cityscapes, *Katawaredoki* skies, and celestial compositions. Bundled images are ready for production installs and public previews; the installer can also use your own local stills.

![Kimi no Na wa GRUB Theme — static 1920x1080 preview](previews/preview.png)

> **Preview note:** public layout previews use the authorized stills bundled in `theme/elements/Themes/`; they are static Cairo renderings, not real GRUB screenshots. The separately captured QEMU image is identified below. Bundled image rights are separate from the code's MIT license; additional local stills remain gitignored unless explicitly authorized for distribution.

| 1280×720 | Long boot entries |
|:---:|:---:|
| ![1280x720 photo preview](previews/preview-1280x720.png) | ![Long names photo preview](previews/preview-long-names.png) |

| Tokyo preset | Sky preset | Fallback preset |
|:---:|:---:|:---:|
| ![Tokyo preset preview](previews/preview-tokyo.png) | ![Sky preset preview](previews/preview-sky.png) | ![Fallback preset preview](previews/preview-fallback.png) |

**Actual GRUB rendering (smoke-tested in headless QEMU):**

![Real GRUB rendering captured in QEMU](previews/real-grub-qemu.png)

The image above is a framebuffer capture from the CI rescue ISO. It is not a static Cairo approximation or a film still.

---

## Normal installation

```bash
git clone https://github.com/MichaelAcostaDev/Kimi-no-Na-wa-GRUB-Theme.git
cd Kimi-no-Na-wa-GRUB-Theme
# Copy your JPEG, PNG, or WebP stills into theme/elements/Themes/
sudo ./scripts/install.sh
```

That single command:

1. Detects your distribution and GRUB paths (UEFI or BIOS).
2. Checks graphical GRUB modules.
3. Discovers every supported image in `theme/elements/Themes/`.
4. Lets you choose a background when more than one image is present (one image is selected automatically).
5. Converts a **copy** of the chosen still to an opaque RGB PNG for GRUB (originals are never overwritten).
6. Backs up `/etc/default/grub`, sets `GRUB_THEME`, copies runtime assets, regenerates `grub.cfg`, and verifies the result.

To use a different still later, run `sudo ./scripts/install.sh` again and pick another file. GRUB uses one static background per install — not a slideshow.

If the library is empty, the installer does not silently change the boot theme: it explains that no personal photographs were found and asks for confirmation before using the bundled fallback. Non-interactive installs require `--background fallback` explicitly.

When the installer sees multiple stills in a terminal, it opens a guided frame picker with color thumbnails. Use `n`/`p` to browse, a number to jump, Enter to choose, and `q` to cancel. Each frame is labeled with its suggested Tokyo, Katawaredoki, or Tiamat scene; `--background SPEC` remains available for scripts.

Advanced diagnostics (`check-system.sh`, `--dry-run`, `import-scene.sh`, backup/restore) remain available but are **not** required for a normal install.
---

## Image library

```text
theme/
└── elements/
    ├── Themes/          ← bundled authorized stills; additional files stay gitignored
    │   ├── tokyo-01.jpg
    │   ├── sky-01.jpg
    │   └── favorite-scene.png
    ├── header.png
    └── ...
```

- Supported inputs: JPEG, JPG, PNG, WebP (when the converter can read them).
- GRUB receives an optimized opaque PNG at 1920×1080 by default (1280×720 and 2560×1440 via `--resolution`).
- Cover-crop keeps 16:9 without stretching. Crop gravity defaults to `center` in `config/image-processing.conf`.
- Spaces and unusual filenames are handled; originals stay in `Themes/`.
- Production photo discovery, thumbnailing, and conversion run in Bash with **ImageMagick** (`magick`, or `convert` + `identify`). The installer tells you the package command for your distro and will not install packages on its own.

Non-interactive install (CI or scripts):

```bash
sudo ./scripts/install.sh --yes --background 2
sudo ./scripts/install.sh --yes --background 'sky-01.jpg'
sudo ./scripts/install.sh --yes --background fallback
```

### Preview a personal photograph locally

```bash
python3 scripts/render-preview.py --local --image 1
# or select by filename
python3 scripts/render-preview.py --local --image 'yourname-animationscreencaps.com-116.jpg'
python3 scripts/render-preview.py --local --output-dir /tmp/kimi-previews
```

This uses the same discovery and conversion pipeline as the installer, writes 1920×1080 and 1280×720 menu and long-name previews to the gitignored `previews/local/` directory, and never copies or modifies the original photograph.

Public `previews/*.png` files use the bundled authorized stills for static layout demonstrations, except the separately identified real-GRUB QEMU capture.

---

## Visual direction

The film still is the protagonist. The menu stays a compact, low-contrast panel on the left so Tokyo skylines, skies, and comet arcs remain open on the right. Presets:

- `theme/presets/tokyo.txt` — slightly lower-left menu for cityscapes.
- `theme/presets/sky.txt` — lower menu for skies and comet frames.
- `theme/presets/fallback.txt` — balanced layout for explicit fallback installs.

The installer picks `tokyo` or `sky` from the filename when `--scene auto` (the default).

---

## Supported environments

| Family | Distributions | Typical GRUB dir | Config generator |
|---|---|---|---|
| Debian | Debian, Ubuntu, Linux Mint, Pop!_OS | `/boot/grub` | `update-grub` / `grub-mkconfig` |
| Arch | Arch Linux, Manjaro, EndeavourOS | `/boot/grub` | `grub-mkconfig -o /boot/grub/grub.cfg` |
| Red Hat | Fedora, RHEL-derivatives | `/boot/grub2` | `grub2-mkconfig -o /boot/grub2/grub.cfg` |
| SUSE | openSUSE Tumbleweed / Leap | `/boot/grub2` | `grub2-mkconfig -o /boot/grub2/grub.cfg` |

UEFI (including Fedora EFI stub protection) and BIOS Legacy are supported. This project never disables Secure Boot. See [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

---

## Uninstall & recovery

```bash
sudo ./scripts/uninstall.sh
./scripts/restore.sh --list
sudo ./scripts/restore.sh --latest
```

Boot entries and unrelated `/etc/default/grub` keys are preserved. `grub.cfg` is never overwritten from a raw copy.

---

## Project structure

```text
├── theme/
│   ├── theme.txt / presets/ / *.pf2 / background.png
│   ├── elements/Themes/     # authorized bundled stills; additional user stills stay ignored
│   ├── elements/            # 9-slice UI + header
│   └── icons/
├── scripts/install.sh       # one-command installer
├── scripts/process-background.sh
├── scripts/lib/photo-picker.sh
├── scripts/lib/common.sh
├── config/image-processing.conf
└── tests/validate.py
```

---

## Documentation

- [Installation](docs/INSTALLATION.md)
- [Asset sources & licensing](docs/ASSET_SOURCES.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Compatibility & Secure Boot](docs/COMPATIBILITY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)

---

## Known limitations

- **Image permissions are scoped.** The bundled stills are authorized for distribution with this project; images added by users remain private by default and require their own redistribution rights.
- **No animations.** GRUB is a static framebuffer. One background per installation.
- **Secure Boot** may ignore custom `.pf2` fonts on some distros.
- **Live boot testing:** static previews and mock-root tests are not proof of real framebuffer rendering. CI includes an optional GRUB rescue ISO/QEMU smoke job, but no real boot or screenshot claim is made unless that job produces and preserves a reviewed actual-GRUB capture. See [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md).

---

## Credits & licensing

- **Code, scripts, UI assets & fallback slate:** MIT License — see [LICENSE](LICENSE).
- **Typography:** PFF2 bitmaps from Noto Sans, Noto Serif, and Liberation Mono (SIL OFL 1.1).
- **Bundled stills:** distributed under separate authorization and not covered by the MIT code license. *Your Name. (Kimi no Na wa.)* remains `©2016「君の名は。」製作委員会`; this is an unofficial, non-commercial community theme, not affiliated with the rights holders.
