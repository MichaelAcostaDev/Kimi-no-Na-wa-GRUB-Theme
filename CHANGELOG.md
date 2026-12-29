# Changelog

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-12-28

### Added
- Native GRUB 2 theme (`theme/theme.txt`) inspired by *Your Name (Kimi no Na wa)*.
- Original twilight splitting-comet background artwork (`1920x1080` opaque RGB PNG, plus `1280x720` and `2560x1440` variants).
- Six custom `grub-mkfont` PFF2 bitmap fonts placed at the theme root for automatic `00_header` loading.
- 64 crisp Cairo-rendered 9-slice UI assets (`elements/`) including translucent glass menu frame, twilight-rose-to-cyan selected pill, slim comet progress bar, hairline scrollbar, terminal box, and minimal header lockup.
- 25 unified minimalist OS and firmware icons (`icons/`, real PNG copies with zero symlinks for FAT32/ESP safety).
- Shared Bash helper library (`scripts/lib/common.sh`) with actual-filesystem GRUB detection, EFI stub wrapper protection (Fedora 34+), atomic `/etc/default/grub` updates, and SHA-256 backup helpers.
- Automated scripts: `check-system.sh`, `install.sh`, `uninstall.sh`, `backup.sh`, `restore.sh`.
- Reproducible asset generator (`scripts/build-assets.py`) and static preview renderer (`scripts/render-preview.py`).
- Static and mock-root end-to-end validation suite (`tests/validate.py`).
- Complete documentation under `docs/` (`ARCHITECTURE.md`, `INSTALLATION.md`, `COMPATIBILITY.md`, `TROUBLESHOOTING.md`).
