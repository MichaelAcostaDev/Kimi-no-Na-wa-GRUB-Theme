# Image Research, Asset Sources & Licensing Report

This document records the verified provenance, legal status, and design evaluation for every visual category researched during the **Cinematic Visual Overhaul** of *Kimi no Na wa GRUB Theme*.

## 1. Copyright Status of Official *Your Name (Kimi no Na wa)* Imagery

Verified directly against the official website ([`https://www.kiminona.com/`](https://www.kiminona.com/)) and CoMix Wave Films' licensing policy ([`cwfilms.jp`](https://www.cwfilms.jp/)):

- **Copyright holders:** `©2016「君の名は。」製作委員会` (*Toho Co., Ltd., CoMix Wave Films, KADOKAWA, JR East Planning, Amuse, voque ting, Lawson HMV Entertainment*) and `©Makoto Shinkai / CoMix Wave Films`.
- **Licensing administration:** CoMix Wave Films directs all inquiries concerning *Your Name.* to **Toho Co., Ltd.** International theatrical/home-video rights are handled regionally (e.g., GKIDS in North America, Anime Limited in the UK).
- **General redistribution status:** Film stills and official promotional wallpapers are not covered by Creative Commons or the repository's MIT license; assume all rights reserved unless separately authorized.
- **Bundled image exception:** The specific stills currently included in `theme/elements/Themes/` have separate authorization for distribution with this project. That authorization does not extend to user-added images or other IMDb/disc captures.
- **Policy enforced in this repository:** Only the explicitly authorized bundled images are included in Git. Additional personal stills remain gitignored by default. Local possession alone is not a redistribution license.

## 2. Candidate Evaluation Log (Publicly Licensed Real-World Photography)

To evaluate whether any freely licensed real-world photography could serve as an authentic public fallback, high-resolution images from Wikimedia Commons were queried, downloaded as temporary inspection thumbnails, and evaluated visually (none were committed to this repository):

| Candidate | Resolution | Verified License | Assessment | Decision |
|---|---|---|---|---|
| `File:Southeast view from the Shinanomachi Station footbridge, 9 December 2024.jpg` | `6000×4000` | CC BY-SA 4.0 | Real *Your Name* filming location, but harsh midday blue sky, heavy road signage, green taxi — lacks the film's twilight/sky magic. | **Rejected** |
| `File:Shinjuku Station South Entrance area at night, Tokyo, Japan (2015-01-24 by calvision @Pixabay 617590).jpg` | `7346×4896` | CC0 | Real Shinjuku nightscape, but crushed black sky and harsh neon billboards — not cohesive with the film's atmospheric grading. | **Rejected** |
| `File:Roppongi at night seen from Shibuya Stream.jpg` | `6383×3759` | CC0 | Flat grey night sky and heavy noise/compression artifacts. | **Rejected** |
| `File:2024-10-20 Shinjuku at night 3.jpg` & `...night 1.jpg` | `5611×3741` / `5391×3594` | CC BY 4.0 | Street-level commercial signage; does not evoke *Your Name*'s skies or cinematic horizons. | **Rejected** |
| `File:2024-10-13 - The comet C2023 A3 captured during sunset.png` & `2024-10-19 - RGB - 2023 A3.png` | `5496×3119` / `5236×3184` | CC BY-SA 4.0 | Monochrome/narrowband telescope exposures of comet C/2023 A3 — scientific imagery, not twilight sky aesthetics. | **Rejected** |

**Outcome:** The project retains its deterministic, minimalist **fallback twilight slate** (`theme/background.png`) for explicit fallback installs, and includes specifically authorized stills in `theme/elements/Themes/` for normal production installs and public static previews.

## 3. Official Sources for Obtaining Authentic Stills (Personal Local Use)

For additional personal stills, obtain high-resolution images from sources you are legally authorized to access, then copy them into `theme/elements/Themes/` and run `sudo ./scripts/install.sh`. New images are gitignored by default and must not be redistributed without separate permission.

1. **Personal Blu-ray / 4K UHD Blu-ray frame captures** (e.g., via `mpv` screenshot key `s` using uncompressed PNG output) of:
   - **Tokyo:** Shinjuku twilight/night skyline, Shinanomachi Station footbridge sunset, Yoyogi / NTT Docomo Tower horizon, Tokyo train crossings at dusk.
   - **Sky:** *Katawaredoki* twilight sky, towering sunlit cumulonimbus clouds, glowing amber-violet horizon.
   - **Comet:** Splitting Tiamat comet streaking across the starry dusk/night sky.
2. **Official promotional sites & distributors** (check individual terms of use — personal desktop use only, never redistribute). **IMDb stills are not freely licensed.** Other sources:
   - Official *Your Name.* site: [`https://www.kiminona.com/`](https://www.kiminona.com/)
   - CoMix Wave Films: [`https://www.cwfilms.jp/`](https://www.cwfilms.jp/)
   - Regional licensed distributors (e.g., Toho, GKIDS, Anime Limited).

## 4. Publicly Redistributable Repository Assets

| Asset | Source / Generation | License |
|---|---|---|
| `theme/background.png` | Deterministic Cairo geometric fallback slate (`scripts/build-assets.py`, zero AI) | MIT |
| `theme/elements/Themes/*.jpg` | Explicitly allowlisted stills bundled for this project | Separate authorization; not covered by MIT |
| `theme/elements/*.png` | Original minimal 9-slice UI panels & header lockup (`scripts/build-assets.py`) | MIT |
| `theme/icons/*.png` | Original minimalist geometric OS/firmware icons (`scripts/build-assets.py`) | MIT |
| `theme/*.pf2` | Converted from Noto Sans, Noto Serif, Liberation Mono via `grub-mkfont` | SIL OFL 1.1 |
| `theme/presets/*.txt` & `theme/theme.txt` | Original GRUB 2 theme configurations | MIT |
