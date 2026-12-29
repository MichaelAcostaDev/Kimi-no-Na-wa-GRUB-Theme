#!/usr/bin/env python3
"""Advanced helper: convert one still and optionally render a local preview.

Normal installation does not require this script. Place images in
theme/elements/Themes/ and run sudo ./scripts/install.sh instead.

This command remains available for diagnostics: extra resolutions, crop
experiments, and gitignored previews under previews/local/.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from image_library import (  # noqa: E402
    GRAVITY_MAP,
    TARGET_CHOICES,
    generated_dir,
    process_image,
    processor_name,
    missing_processor_message,
    probe_image,
    read_processing_config,
    safe_stem,
    suggest_preset,
)

PRESETS_DIR = ROOT / "theme" / "presets"
SCENE_PRESET_MAP = {
    "tokyo": "tokyo.txt",
    "sky": "sky.txt",
    "comet": "sky.txt",
    "fallback": "fallback.txt",
}


def main() -> int:
    cfg = read_processing_config()
    parser = argparse.ArgumentParser(
        description="Advanced conversion of a single still (optional; the installer does this automatically)."
    )
    parser.add_argument("image", type=Path, help="Path to a JPEG/PNG/WebP still")
    parser.add_argument(
        "--scene",
        default="",
        choices=("", "tokyo", "sky", "comet"),
        help="Optional layout hint used only for local previews",
    )
    parser.add_argument("--crop", default=cfg["crop"], choices=tuple(GRAVITY_MAP.keys()))
    parser.add_argument("--scrim", default=cfg["scrim"], choices=("none", "subtle", "menu"))
    parser.add_argument("--allow-upscale", action="store_true")
    parser.add_argument("--no-preview", action="store_true")
    args = parser.parse_args()

    src = args.image.expanduser().resolve()
    if not src.is_file():
        print(f"Error: Source image not found: {src}", file=sys.stderr)
        return 1

    if not processor_name():
        print(missing_processor_message(), file=sys.stderr)
        return 2

    orig_w, orig_h, orig_fmt = probe_image(src)
    print(f"[INFO] Source: {src.name} ({orig_w}x{orig_h}, {orig_fmt})")
    if orig_w < orig_h:
        print("[WARN] Portrait image: landscape GRUB displays will crop most of the height.")

    out_dir = generated_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = safe_stem(src)
    outputs: list[Path] = []
    for tw, th in TARGET_CHOICES:
        if tw == 2560 and orig_w < 2200 and not args.allow_upscale:
            print(f"[INFO] Skipping {tw}x{th} (source width {orig_w}px; pass --allow-upscale to force).")
            continue
        dest = out_dir / f"{stem}-{tw}x{th}.png"
        process_image(src, dest, tw, th, args.crop, args.scrim)
        print(f"[ OK ] {dest.relative_to(ROOT)} ({tw}x{th}, opaque RGB PNG, {dest.stat().st_size // 1024} KiB)")
        outputs.append(dest)

    if not args.no_preview and outputs:
        scene = args.scene or suggest_preset(src)
        preset_path = PRESETS_DIR / SCENE_PRESET_MAP.get(scene, "tokyo.txt")
        renderer = ROOT / "scripts" / "render-preview.py"
        local_previews = ROOT / "previews" / "local"
        local_previews.mkdir(parents=True, exist_ok=True)
        for dest in outputs:
            if dest.name.endswith("-1920x1080.png"):
                w, h = 1920, 1080
            elif dest.name.endswith("-1280x720.png"):
                w, h = 1280, 720
            else:
                continue
            import subprocess

            subprocess.run(
                [
                    sys.executable,
                    str(renderer),
                    "--preset",
                    str(preset_path),
                    "--background",
                    str(dest),
                    "--output",
                    str(local_previews / dest.name),
                    "--width",
                    str(w),
                    "--height",
                    str(h),
                ],
                check=True,
            )

    print("\n[DONE] Original image was not modified.")
    print("Place stills in theme/elements/Themes/ and run: sudo ./scripts/install.sh")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
