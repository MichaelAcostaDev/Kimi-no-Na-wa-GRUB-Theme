"""Discover and convert personal stills in theme/elements/Themes/ for GRUB 2.

Originals are never overwritten. Processed opaque RGB PNGs are written to
theme/.generated/ (gitignored). ImageMagick is preferred; Pillow is used
when magick is unavailable.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
THEME = ROOT / "theme"
DEFAULT_LIBRARY = THEME / "elements" / "Themes"
DEFAULT_GENERATED = THEME / ".generated"
DEFAULT_CONFIG = ROOT / "config" / "image-processing.conf"

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
GRAVITY_MAP = {
    "center": "center",
    "left": "west",
    "right": "east",
    "top": "north",
    "bottom": "south",
}
PIL_GRAVITY = {
    "center": (0.5, 0.5),
    "left": (0.0, 0.5),
    "right": (1.0, 0.5),
    "top": (0.5, 0.0),
    "bottom": (0.5, 1.0),
}
TARGET_CHOICES = ((1280, 720), (1920, 1080), (2560, 1440))
PRESET_KEYWORDS = {
    "tokyo": ("tokyo", "shinjuku", "shibuya", "shinanomachi", "yoyogi", "city", "nightscape"),
    "sky": ("sky", "cloud", "kataware", "sunset", "twilight", "dusk", "comet", "tiamat", "star"),
}


def library_dir() -> Path:
    override = os.environ.get("KIMI_LIBRARY_DIR", "").strip()
    return Path(override).expanduser() if override else DEFAULT_LIBRARY


def generated_dir() -> Path:
    override = os.environ.get("KIMI_GENERATED_DIR", "").strip()
    return Path(override).expanduser() if override else DEFAULT_GENERATED


def read_processing_config(path: Path | None = None) -> dict[str, str]:
    cfg = {"resolution": "1920x1080", "crop": "center", "scrim": "none"}
    target = path or DEFAULT_CONFIG
    if not target.is_file():
        return cfg
    for raw in target.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key, val = key.strip().lower(), val.strip().lower()
        if key in cfg and val:
            cfg[key] = val
    return cfg


def parse_resolution(value: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d+)x(\d+)", value.strip())
    if not m:
        raise ValueError(f"Invalid resolution '{value}'. Use WxH such as 1920x1080.")
    return int(m.group(1)), int(m.group(2))


def discover_images(directory: Path | None = None) -> list[Path]:
    folder = directory or library_dir()
    if not folder.is_dir():
        return []
    found: list[Path] = []
    for entry in folder.iterdir():
        if not entry.is_file() or entry.name.startswith("."):
            continue
        if entry.suffix.lower() in SUPPORTED_EXTENSIONS:
            found.append(entry)
    return sorted(found, key=lambda p: p.name.lower())


def safe_stem(path: Path) -> str:
    stem = unicodedata.normalize("NFKD", path.stem)
    stem = stem.encode("ascii", "ignore").decode("ascii")
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._")
    return stem or "background"


def suggest_preset(path: Path) -> str:
    name = path.name.lower()
    for preset, words in PRESET_KEYWORDS.items():
        if any(word in name for word in words):
            return preset
    return "tokyo"


def magick_bin() -> str | None:
    return shutil.which("magick") or shutil.which("convert")


def pillow_available() -> bool:
    try:
        import PIL.Image  # noqa: F401

        return True
    except ImportError:
        return False


def processor_name() -> str | None:
    if magick_bin():
        return "imagemagick"
    if pillow_available():
        return "pillow"
    return None


def missing_processor_message(distro_id: str = "") -> str:
    distro = (distro_id or "").lower()
    if distro in {"arch", "manjaro", "endeavouros", "cachyos"}:
        hint = "sudo pacman -S imagemagick"
    elif distro in {"fedora", "rhel", "centos", "rocky", "almalinux"}:
        hint = "sudo dnf install ImageMagick"
    elif distro in {"opensuse", "suse", "opensuse-tumbleweed", "opensuse-leap"}:
        hint = "sudo zypper install ImageMagick"
    else:
        hint = "sudo apt install imagemagick"
    return (
        "Image conversion requires ImageMagick (preferred) or Python Pillow.\n"
        f"  Install ImageMagick: {hint}\n"
        "  Or install Pillow:    python3 -m pip install --user Pillow\n"
        "The installer will not install packages without your authorization."
    )


def probe_image(src: Path) -> tuple[int, int, str]:
    magick = magick_bin()
    if magick:
        magick_name = Path(magick).name.lower()
        if magick_name == "identify":
            identify_cmd = [magick]
        elif magick_name == "magick":
            identify_cmd = [magick, "identify"]
        else:
            # ImageMagick 6 exposes `identify` and `convert` separately.
            identify_bin = shutil.which("identify")
            if not identify_bin:
                raise RuntimeError("ImageMagick identify tool is unavailable.")
            identify_cmd = [identify_bin]
        res = subprocess.run(
            [*identify_cmd, "-format", "%w %h %m", str(src)],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Could not read image '{src.name}': {res.stderr.strip() or res.stdout.strip()}")
        parts = res.stdout.strip().split()
        if len(parts) < 3:
            raise RuntimeError(f"Unexpected identify output for '{src.name}': {res.stdout!r}")
        return int(parts[0]), int(parts[1]), parts[2]
    if pillow_available():
        from PIL import Image

        with Image.open(src) as im:
            return im.width, im.height, (im.format or src.suffix.lstrip(".")).upper()
    raise RuntimeError("No image processor available.")


def png_is_opaque_rgb(path: Path) -> bool:
    header = path.read_bytes()[:26]
    return header[:8] == b"\x89PNG\r\n\x1a\n" and header[25] == 2


def _run_magick(cmd: list[str]) -> None:
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        detail = (res.stderr or res.stdout).strip() or f"exit {res.returncode}"
        raise RuntimeError(detail)


def _process_with_magick(
    src: Path,
    dest: Path,
    width: int,
    height: int,
    crop: str,
    scrim: str,
) -> None:
    magick = magick_bin()
    if not magick:
        raise RuntimeError("ImageMagick is not installed.")
    gravity = GRAVITY_MAP[crop]
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd: list[str] = [
        magick,
        str(src),
        "-auto-orient",
        "-resize",
        f"{width}x{height}^",
        "-gravity",
        gravity,
        "-extent",
        f"{width}x{height}",
    ]
    if scrim in {"subtle", "menu"}:
        alpha = "0.28" if scrim == "subtle" else "0.42"
        overlay = f"gradient:rgba(5,8,22,{alpha})-rgba(5,8,22,0)"
        cmd.extend(
            [
                "(",
                "-size",
                f"{width}x{height}",
                overlay,
                "-rotate",
                "90",
                ")",
                "-compose",
                "over",
                "-composite",
            ]
        )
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
        _run_magick(cmd)
    except RuntimeError as exc:
        raise RuntimeError(f"Could not process '{src.name}': {exc}") from exc


def _process_with_pillow(
    src: Path,
    dest: Path,
    width: int,
    height: int,
    crop: str,
    scrim: str,
) -> None:
    from PIL import Image, ImageDraw

    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with Image.open(src) as im:
            im = im.convert("RGB")
            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", 3)

            def cover(image):
                src_w, src_h = image.size
                scale = max(width / src_w, height / src_h)
                new_w = max(width, int(round(src_w * scale)))
                new_h = max(height, int(round(src_h * scale)))
                resized = image.resize((new_w, new_h), resample=resample)
                fx, fy = PIL_GRAVITY[crop]
                left = int(round((new_w - width) * fx))
                top = int(round((new_h - height) * fy))
                left = max(0, min(left, new_w - width))
                top = max(0, min(top, new_h - height))
                return resized.crop((left, top, left + width, top + height))

            canvas = cover(im)
            if scrim in {"subtle", "menu"}:
                overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                draw = ImageDraw.Draw(overlay)
                strength = 70 if scrim == "subtle" else 105
                band = int(width * 0.42)
                for x in range(band):
                    alpha = int(strength * (1.0 - x / max(band, 1)))
                    draw.line([(x, 0), (x, height)], fill=(5, 8, 22, alpha))
                canvas = Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB")
            canvas.save(dest, format="PNG", optimize=True)
    except Exception as exc:  # noqa: BLE001 — surface a clear conversion error
        raise RuntimeError(f"Could not process '{src.name}': {exc}") from exc


def process_image(
    src: Path,
    dest: Path,
    width: int,
    height: int,
    crop: str = "center",
    scrim: str = "none",
) -> Path:
    if not src.is_file():
        raise RuntimeError(f"Source image not found: {src}")
    if crop not in GRAVITY_MAP:
        raise RuntimeError(f"Unknown crop '{crop}'. Choose: {', '.join(GRAVITY_MAP)}")
    if scrim not in {"none", "subtle", "menu"}:
        raise RuntimeError("Unknown scrim. Choose: none, subtle, menu.")

    backend = processor_name()
    if backend == "imagemagick":
        _process_with_magick(src, dest, width, height, crop, scrim)
    elif backend == "pillow":
        _process_with_pillow(src, dest, width, height, crop, scrim)
    else:
        raise RuntimeError(missing_processor_message())

    if not dest.is_file():
        raise RuntimeError(f"Conversion produced no output for '{src.name}'.")
    if not png_is_opaque_rgb(dest):
        raise RuntimeError(f"Converted PNG for '{src.name}' is not an opaque RGB PNG required by GRUB.")
    return dest


def processed_path_for(src: Path, width: int, height: int) -> Path:
    digest = hashlib.sha256(str(src.resolve()).encode("utf-8")).hexdigest()[:10]
    return generated_dir() / f"{safe_stem(src)}-{digest}-{width}x{height}.png"


def image_records(directory: Path | None = None) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for index, path in enumerate(discover_images(directory), start=1):
        rec: dict[str, object] = {
            "index": index,
            "name": path.name,
            "path": str(path),
            "preset": suggest_preset(path),
        }
        try:
            w, h, fmt = probe_image(path)
            rec["width"] = w
            rec["height"] = h
            rec["format"] = fmt
        except RuntimeError as exc:
            if str(exc) != "No image processor available.":
                rec["error"] = str(exc)
        records.append(rec)
    return records


def resolve_selection(spec: str, records: list[dict[str, object]]) -> dict[str, object]:
    if spec.lower() == "fallback":
        raise KeyError("fallback")
    if spec.isdigit():
        idx = int(spec)
        for rec in records:
            if rec["index"] == idx:
                return rec
        raise RuntimeError(f"No library image numbered {idx}.")
    lowered = spec.lower()
    matches = [rec for rec in records if str(rec["name"]).lower() == lowered]
    if not matches:
        matches = [rec for rec in records if lowered in str(rec["name"]).lower()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        names = ", ".join(str(m["name"]) for m in matches)
        raise RuntimeError(f"Background '{spec}' is ambiguous: {names}")
    raise RuntimeError(f"No library image matching '{spec}'.")


def _b64(value: object) -> str:
    return base64.b64encode(str(value).encode("utf-8")).decode("ascii")


def dump_records_text(records: list[dict[str, object]]) -> str:
    lines = []
    for rec in records:
        if "error" in rec:
            extra = f"unreadable: {rec['error']}"
        elif "width" in rec:
            extra = f"{rec['width']}x{rec['height']} {rec['format']}"
        else:
            extra = ""
        lines.append("|".join((_b64(rec["index"]), _b64(rec["path"]), _b64(rec["name"]), _b64(rec["preset"]), _b64(extra))))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Discover and convert personal stills in theme/elements/Themes/."
    )
    parser.add_argument("--list", action="store_true", help="Print discovered library images")
    parser.add_argument("--list-json", action="store_true", help="Print discovery records as JSON")
    parser.add_argument("--check-deps", action="store_true", help="Verify an image processor is available")
    parser.add_argument("--library", type=Path, help="Override image library directory")
    parser.add_argument("--process", type=Path, help="Convert one source image to a GRUB PNG")
    parser.add_argument("--output", type=Path, help="Destination PNG path")
    parser.add_argument("--width", type=int, default=0)
    parser.add_argument("--height", type=int, default=0)
    parser.add_argument("--crop", default="")
    parser.add_argument("--scrim", default="")
    parser.add_argument("--distro-id", default="", help="Used only for missing-dependency hints")
    args = parser.parse_args(argv)

    if args.check_deps:
        name = processor_name()
        if not name:
            print(missing_processor_message(args.distro_id), file=sys.stderr)
            return 2
        print(name)
        return 0

    folder = args.library.expanduser() if args.library else library_dir()

    if args.list or args.list_json:
        records = image_records(folder)
        if args.list_json:
            print(json.dumps(records, indent=2))
        else:
            print(dump_records_text(records))
        return 0

    if args.process:
        cfg = read_processing_config()
        crop = args.crop or cfg["crop"]
        scrim = args.scrim or cfg["scrim"]
        if args.width and args.height:
            width, height = args.width, args.height
        else:
            width, height = parse_resolution(cfg["resolution"])
        dest = args.output or processed_path_for(args.process, width, height)
        try:
            w, h, fmt = probe_image(args.process)
            print(f"[INFO] Source: {args.process.name} ({w}x{h}, {fmt})", file=sys.stderr)
            if w < h:
                print("[WARN] Portrait image: landscape GRUB displays will crop most of the height.", file=sys.stderr)
            process_image(args.process, dest, width, height, crop, scrim)
        except RuntimeError as exc:
            print(f"[FAIL] {exc}", file=sys.stderr)
            return 1
        print(str(dest))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
