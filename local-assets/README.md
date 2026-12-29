# Local Film Assets Directory (Gitignored)

Place your **own legally obtained, authentic *Your Name (Kimi no Na wa)* images** here for personal local use. **All image files inside these folders are excluded by `.gitignore`** so copyrighted film frames or official promotional wallpapers are never accidentally committed to a public repository.

## Folder Structure

| Directory | Scene Type | Recommended Film Imagery |
|---|---|---|
| `local-assets/tokyo/` | `tokyo` | Shinjuku twilight/night skyline, Shinanomachi Station footbridge sunset, Yoyogi / NTT Docomo Tower view, Tokyo train crossings at dusk |
| `local-assets/sky/` | `sky` | *Katawaredoki* twilight sky, towering sunlit cumulonimbus clouds, glowing violet-rose sunset horizon |
| `local-assets/comet/` | `comet` | Splitting Tiamat comet streaking across the starry dusk/night sky |
| `local-assets/processed/` | *(auto-generated)* | Optimized opaque RGB PNGs (`1920x1080`, `1280x720`, `2560x1440`) created by `scripts/import-scene.py` |

## Recommended Image Specs

- **Aspect ratio:** `16:9` widescreen (16:10 also crops cleanly with `--crop`).
- **Resolution:** `1920x1080` minimum (`2560x1440` or `3840x2160` preferred for sharpest results).
- **Composition:** Look for frames where the **left 35–40%** has relatively calm sky, dusk shadow, or distant buildings so the discreet GRUB menu never obscures the focal skyline or comet.
- **Avoid:** Embedded subtitles, watermarks, low-res compressed thumbnails, or heavy logos.

## Quick Import & Preview

```bash
# Import an authentic Tokyo frame from your local copy
./scripts/import-scene.py local-assets/tokyo/shinjuku-dusk.png --scene tokyo --scrim subtle

# Import an authentic sky/comet frame
./scripts/import-scene.py local-assets/sky/katawaredoki.png --scene sky --scrim subtle

# Inspect the generated local previews (gitignored under previews/local/)
ls -lh previews/local/

# Install with your chosen scene preset
sudo ./scripts/install.sh --scene tokyo
```

See [docs/ASSET_SOURCES.md](../docs/ASSET_SOURCES.md) for verified copyright status, official sources, and legal guidelines.
