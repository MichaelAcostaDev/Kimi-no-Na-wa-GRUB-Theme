# Changelog

All notable changes to this project will be documented in this file.

## [2.2.0] - 2026-12-28

### Added — Personal photograph preview and fallback safety
- Added `scripts/render-preview.py --local` to discover and render real photographs from `theme/elements/Themes/` using the installer conversion pipeline.
- Added 1920×1080 and 1280×720 local menu and long-name preview output under gitignored `previews/local/`.
- Made fallback behavior explicit: empty libraries require confirmation, and non-interactive installs require `--background fallback`.
- Added base64-safe image list parsing for filenames with spaces and shell-sensitive characters.
- Added unique generated filenames so duplicate stems cannot overwrite generated processing copies.

## [2.1.1] - 2026-12-28

### Changed — Release readiness pass
- **Previews:** Added current 1920×1080, 1280×720, long-entry, Tokyo, Sky, and fallback public previews generated from deterministic synthetic backgrounds. Added `previews/real-grub-qemu.png`, a captured real-GRUB framebuffer from the CI rescue ISO. Synthetic previews are not film imagery.
- **CI:** Added `.github/workflows/ci.yml` for Python/Bash syntax, asset validation, ImageMagick/Pillow conversion, mock-root lifecycle tests, preview generation, and an optional GRUB rescue ISO/QEMU smoke job.
- **Compatibility docs:** Removed obsolete resolution references and documented the distinction between static previews and live GRUB validation.
- **Validation:** Added a Pillow backend test and corrected image-library parsing used by system diagnostics.

## [2.1.0] - 2026-12-28

### Changed — Personal image library and one-command install
- **Library:** `theme/elements/Themes/` is the drop folder for user stills (JPEG, PNG, WebP). Git ignores the images and keeps `.gitkeep` / README so the directory exists in a clone.
- **Installer:** `sudo ./scripts/install.sh` discovers stills, offers numbered selection, converts a copy to an opaque RGB PNG, installs that file as the GRUB desktop image, and leaves originals untouched.
- **Dependencies:** Missing ImageMagick/Pillow is reported with distro-specific install commands; packages are never installed automatically.
- **Preserved:** Backups, uninstall, restore, cross-distro path detection, and `import-scene.py` as an optional diagnostic tool.

## [2.0.0] - 2026-12-28

### Changed — Cinematic Visual Overhaul & Copyright Hygiene
- **Removed** AI-generated background imagery from the public repository (`theme/background.png` and `theme/backgrounds/twilight-*.png`).
- **Redesigned** all GRUB UI elements (`scripts/build-assets.py`) to be ultra-minimal, discreet, and cinema-grade so authentic Tokyo and sky film stills remain the unmistakable protagonist (lighter translucent scrim, 2px *kumihimo*-inspired selection hairline, 3px countdown bar, compact theatrical title lockup).
- **Added** deterministic, non-AI twilight celestial fallback canvas (`theme/background.png`) so the repository stays cleanly installable even before local stills are imported.
- **Added** scene-tuned GRUB 2 layout presets under `theme/presets/`: `tokyo.txt`, `sky.txt`, and `fallback.txt`.
- **Deprecated the former separate local asset workflow:** the normal workflow is now the gitignored `theme/elements/Themes/` library used directly by the installer and preview renderer.
- **Updated** `scripts/install.sh` with `--scene auto|fallback|tokyo|sky|comet` support and `scripts/check-system.sh` with local scene detection.
- **Updated** `scripts/render-preview.py` to support arbitrary `--preset` / `--background` / `--output` renders.
- **Updated** `tests/validate.py` to validate all 4 presets, `.gitignore` copyright guards, end-to-end `import-scene.py` processing, and preset switching alongside Arch/Ubuntu/Fedora mock-root lifecycle tests.
- **Added** verified copyright, Wikimedia evaluation, and official sourcing report in `docs/ASSET_SOURCES.md`.

## [1.0.0] - 2026-12-28

### Added
- Initial native GRUB 2 theme implementation, modular cross-distro Bash scripts (`install.sh`, `uninstall.sh`, `backup.sh`, `restore.sh`, `check-system.sh`, `lib/common.sh`), PFF2 bitmap fonts, 25 minimalist OS/firmware icons, documentation, and mock-root validation suite.
