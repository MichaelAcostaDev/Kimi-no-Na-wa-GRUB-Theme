#!/usr/bin/env python3
"""Import and optimize user-supplied local Your Name film stills for GRUB 2.

Processes authentic local images (e.g., Tokyo skyline, Katawaredoki twilight sky,
or Tiamat comet frames obtained legally for personal use) into lean, opaque
GRUB-compatible RGB PNGs inside the gitignored `local-assets/processed/`
directory, and renders local layout previews under `previews/local/`.

Copyright safety:
- Never commits, uploads, or copies images into public repository folders.
- Records provenance notes only in gitignored `local-assets/sources.local.json`.
"""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_DIR = ROOT / "local-assets"
PROCESSED_DIR = LOCAL_DIR / "processed"
SOURCES_FILE = LOCAL_DIR / "sources.local.json"
LOCAL_PREVIEWS = ROOT / "previews" / "local"
PRESETS_DIR = ROOT / "theme" / "presets"

VALID_SCENES = ("tokyo", "sky", "comet")
TARGET_RES = ((1920, 1080), (1280, 720), (2560, 1440))
GRAVITY_MAP = {
    "center": "center",
    "left": "west",
    "right": "east",
    "top": "north",
    "bottom": "south",
}
SCENE_PRESET_MAP = {
    "tokyo": "tokyo.txt",
    "sky": "sky.txt",
    "comet": "sky.txt",
}


def require_magick() -> str:
    magick = shutil.which("magick")
    if not magick:
        raise SystemExit(
            "Error: ImageMagick ('magick') is required for scripts/import-scene.py.\n"
            "Install it via your package manager (e.g., imagemagick) and retry."
        )
    return magick


def probe_image(magick: str, src: Path) -> tuple[int, int, str]:
    res = subprocess.run(
        [magick, "identify", "-format", "%w %h %m", str(src)],
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise SystemExit(f"Error: Could not read image '{src}': {res.stderr.strip()}")
    parts = res.stdout.strip().split()
    if len(parts) < 3:
        raise SystemExit(f"Error: Unexpected identify output for '{src}': {res.stdout!r}")
    return int(parts[0]), int(parts[1]), parts[2]


def build_scrim_overlay(w: int, h: int, strength: str, out_path: Path) -> None:
    """Create a whisper-soft edge readability scrim that preserves film color grading."""
    import cairo

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    if strength == "subtle":
        # Gentle dark gradient only behind the left menu area
        grad = cairo.LinearGradient(0, 0, w * 0.62, 0)
        grad.add_color_stop_rgba(0.00, 0.02, 0.03, 0.08, 0.42)
        grad.add_color_stop_rgba(0.55, 0.02, 0.03, 0.08, 0.22)
        grad.add_color_stop_rgba(1.00, 0.02, 0.03, 0.08, 0.00)
        ctx.set_source(grad)
        ctx.rectangle(0, 0, w, h)
        ctx.fill()

        # Tiny bottom vignette so countdown text stays crisp over bright city streets
        bgrad = cairo.LinearGradient(0, h * 0.72, 0, h)
        bgrad.add_color_stop_rgba(0.0, 0.02, 0.03, 0.08, 0.00)
        bgrad.add_color_stop_rgba(1.0, 0.02, 0.03, 0.08, 0.34)
        ctx.set_source(bgrad)
        ctx.rectangle(0, h * 0.72, w, h * 0.28)
        ctx.fill()
    elif strength == "menu":
        # Slightly stronger soft scrim for bright daytime Tokyo cloud scenes
        grad = cairo.LinearGradient(0, 0, w * 0.68, 0)
        grad.add_color_stop_rgba(0.00, 0.02, 0.03, 0.08, 0.56)
        grad.add_color_stop_rgba(0.58, 0.02, 0.03, 0.08, 0.30)
        grad.add_color_stop_rgba(1.00, 0.02, 0.03, 0.08, 0.00)
        ctx.set_source(grad)
        ctx.rectangle(0, 0, w, h)
        ctx.fill()

        bgrad = cairo.LinearGradient(0, h * 0.68, 0, h)
        bgrad.add_color_stop_rgba(0.0, 0.02, 0.03, 0.08, 0.00)
        bgrad.add_color_stop_rgba(1.0, 0.02, 0.03, 0.08, 0.44)
        ctx.set_source(bgrad)
        ctx.rectangle(0, h * 0.68, w, h * 0.32)
        ctx.fill()

    surf.write_to_png(str(out_path))


def process_variant(
    magick: str,
    src: Path,
    dest: Path,
    w: int,
    h: int,
    crop: str,
    scrim: str,
) -> None:
    gravity = GRAVITY_MAP[crop]
    cmd = [
        magick,
        str(src),
        "-auto-orient",
        "-resize",
        f"{w}x{h}^",
        "-gravity",
        gravity,
        "-extent",
        f"{w}x{h}",
    ]

    scrim_tmp: Path | None = None
    if scrim != "none":
        scrim_tmp = PROCESSED_DIR / f".scrim-{w}x{h}.png"
        build_scrim_overlay(w, h, scrim, scrim_tmp)
        cmd.extend([str(scrim_tmp), "-composite"])

    cmd.extend(
        [
            "-alpha",
            "off",
            "-strip",
            "-colorspace",
            "sRGB",
            "-define",
            "png:color-type=2",
            "-define",
            "png:compression-level=9",
            str(dest),
        ]
    )
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    finally:
        if scrim_tmp and scrim_tmp.exists():
            scrim_tmp.unlink()


def update_local_manifest(
    scene: str,
    src: Path,
    orig_w: int,
    orig_h: int,
    orig_fmt: str,
    crop: str,
    scrim: str,
    note: str,
    outputs: list[str],
) -> None:
    data: dict = {}
    if SOURCES_FILE.is_file():
        try:
            data = json.loads(SOURCES_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    data[scene] = {
        "source_file": str(src),
        "original_resolution": f"{orig_w}x{orig_h}",
        "original_format": orig_fmt,
        "crop": crop,
        "scrim": scrim,
        "note": note,
        "preset": f"theme/presets/{SCENE_PRESET_MAP[scene]}",
        "outputs": outputs,
        "imported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    SOURCES_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Import and optimize authentic local Your Name film stills for GRUB 2."
    )
    parser.add_argument("image", type=Path, help="Path to user-supplied image file (JPG/PNG/WebP/TIFF)")
    parser.add_argument("--scene", required=True, choices=VALID_SCENES, help="Scene slot to populate")
    parser.add_argument(
        "--crop",
        default="center",
        choices=tuple(GRAVITY_MAP.keys()),
        help="Crop gravity when adapting aspect ratio (default: center)",
    )
    parser.add_argument(
        "--scrim",
        default="subtle",
        choices=("none", "subtle", "menu"),
        help="Optional left/bottom readability scrim (preserves film colors; default: subtle)",
    )
    parser.add_argument("--note", default="", help="Optional private provenance note (stored locally only)")
    parser.add_argument("--allow-upscale", action="store_true", help="Allow generating 2560x1440 from smaller sources")
    parser.add_argument("--no-preview", action="store_true", help="Skip rendering previews/local/")
    args = parser.parse_args()

    src = args.image.expanduser().resolve()
    if not src.is_file():
        raise SystemExit(f"Error: Source image not found: {src}")

    magick = require_magick()
    orig_w, orig_h, orig_fmt = probe_image(magick, src)
    aspect = orig_w / max(orig_h, 1)
    print(f"[INFO] Source: {src.name} ({orig_w}x{orig_h}, {orig_fmt}, aspect {aspect:.2f}:1)")

    if orig_w < orig_h:
        print("[WARN] Portrait image detected! GRUB displays are landscape; cropping will remove most of the height.")
    if orig_w < 1280:
        print("[WARN] Source width is below 1280px; image may appear soft at 1920x1080.")
    if aspect < 1.45 or aspect > 2.15:
        print(f"[WARN] Aspect ratio {aspect:.2f}:1 differs substantially from 16:9 (1.78:1); verify --crop '{args.crop}'.")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    outputs: list[str] = []

    for tw, th in TARGET_RES:
        if tw == 2560 and orig_w < 2200 and not args.allow_upscale:
            print(f"[INFO] Skipping {tw}x{th} (source width {orig_w}px < 2200px; pass --allow-upscale to force).")
            continue
        out_file = PROCESSED_DIR / f"{args.scene}-{tw}x{th}.png"
        process_variant(magick, src, out_file, tw, th, args.crop, args.scrim)
        size_kb = out_file.stat().st_size // 1024
        print(f"[ OK ] Generated {out_file.relative_to(ROOT)} ({tw}x{th}, opaque RGB PNG, {size_kb} KiB)")
        outputs.append(str(out_file.relative_to(ROOT)))

    update_local_manifest(args.scene, src, orig_w, orig_h, orig_fmt, args.crop, args.scrim, args.note, outputs)
    print(f"[ OK ] Updated gitignored provenance log: {SOURCES_FILE.relative_to(ROOT)}")

    if not args.no_preview:
        LOCAL_PREVIEWS.mkdir(parents=True, exist_ok=True)
        preset_path = PRESETS_DIR / SCENE_PRESET_MAP[args.scene]
        bg_1080 = PROCESSED_DIR / f"{args.scene}-1920x1080.png"
        bg_720 = PROCESSED_DIR / f"{args.scene}-1280x720.png"
        renderer = ROOT / "scripts" / "render-preview.py"
        subprocess.run(
            [
                sys.executable,
                str(renderer),
                "--preset",
                str(preset_path),
                "--background",
                str(bg_1080),
                "--output",
                str(LOCAL_PREVIEWS / f"{args.scene}-1920x1080.png"),
                "--width",
                "1920",
                "--height",
                "1080",
            ],
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                str(renderer),
                "--preset",
                str(preset_path),
                "--background",
                str(bg_720),
                "--output",
                str(LOCAL_PREVIEWS / f"{args.scene}-1280x720.png"),
                "--width",
                "1280",
                "--height",
                "720",
            ],
            check=True,
        )

    print(f"\n[DONE] Ready to install locally: sudo ./scripts/install.sh --scene {args.scene}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
