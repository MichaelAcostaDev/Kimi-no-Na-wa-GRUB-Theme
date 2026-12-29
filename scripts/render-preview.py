#!/usr/bin/env python3
"""Static Cairo mockup renderer for the Kimi no Na wa GRUB 2 theme.

Reads ANY theme.txt preset and renders the ACTUAL assets (background image,
elements/header.png, 9-slice styled boxes, icons/*.png) at any target
resolution so layout, contrast, wrapping, and scrolling can be inspected
without rebooting.

Supports both:
- Public previews using the bundled stills (default, no arguments)
- Synthetic fallback previews when no stills are available
- Local scene previews via --preset / --background / --output (called by
  scripts/import-scene.sh and saved under gitignored previews/local/)

NOTE: These Cairo mockups do not reproduce GRUB's exact font/widget rendering or
live timeout. Use scripts/preview-grub.sh for an actual GRUB framebuffer preview.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import cairo

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "theme"
PREVIEWS = ROOT / "previews"
PROCESSOR = ROOT / "scripts" / "process-background.sh"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def discover_images(directory: Path) -> list[Path]:
    return sorted(
        (
            path
            for path in directory.iterdir()
            if path.is_file() and not path.name.startswith(".") and path.suffix.lower() in IMAGE_EXTENSIONS
        ),
        key=lambda path: path.name.casefold(),
    ) if directory.is_dir() else []


def read_processing_config() -> dict[str, str]:
    config = {"resolution": "1920x1080", "crop": "center", "scrim": "none"}
    path = ROOT / "config" / "image-processing.conf"
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = (part.strip().lower() for part in line.split("=", 1))
                if key in config and value:
                    config[key] = value
    return config


def process_image(src: Path, dest: Path, width: int, height: int, crop: str, scrim: str) -> Path:
    result = subprocess.run(
        [
            "bash",
            str(PROCESSOR),
            "--process",
            str(src),
            "--output",
            str(dest),
            "--width",
            str(width),
            "--height",
            str(height),
            "--crop",
            crop,
            "--scrim",
            scrim,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"Could not convert image {src}.")
    return dest


def suggest_preset(path: Path) -> str:
    name = path.name.casefold()
    if any(word in name for word in ("sky", "cloud", "kataware", "sunset", "twilight", "dusk", "comet", "tiamat", "star")):
        return "sky"
    return "tokyo"


def image_records(directory: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    magick = shutil.which("magick")
    identify = [magick, "identify"] if magick else [shutil.which("identify") or "identify"]
    for index, path in enumerate(discover_images(directory), start=1):
        record: dict[str, object] = {
            "index": index,
            "name": path.name,
            "path": str(path),
            "preset": suggest_preset(path),
        }
        result = subprocess.run(
            [*identify, "-ping", "-format", "%w|%h|%m", str(path)],
            capture_output=True,
            text=True,
        )
        if result.returncode:
            record["error"] = result.stderr.strip() or "ImageMagick could not read this image"
        else:
            width, height, image_format = result.stdout.split("|", 2)
            record.update(width=int(width), height=int(height), format=image_format)
        records.append(record)
    return records


def resolve_selection(spec: str, records: list[dict[str, object]]) -> dict[str, object]:
    if spec.lower() == "fallback":
        raise KeyError("fallback")
    matches = [record for record in records if str(record["index"]) == spec] if spec.isdigit() else []
    if not matches:
        matches = [record for record in records if str(record["name"]).casefold() == spec.casefold()]
    if not matches:
        matches = [record for record in records if spec.casefold() in str(record["name"]).casefold()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise RuntimeError(f"Image selection '{spec}' is ambiguous.")
    raise RuntimeError(f"No library image matching '{spec}'.")


def parse_dim(expr: str, total: int) -> int:
    expr = expr.strip()
    m = re.match(r"^(?:(-?\d+)%)?([+-]?\d+)?$", expr)
    if not m:
        raise ValueError(f"Unsupported dimension: {expr}")
    pct = int(m.group(1)) if m.group(1) else 0
    px = int(m.group(2)) if m.group(2) else 0
    return int(round(total * pct / 100.0)) + px


def parse_preset(preset_path: Path) -> tuple[dict[str, str], list[tuple[str, dict[str, str]]]]:
    globals_map: dict[str, str] = {}
    components: list[tuple[str, dict[str, str]]] = []
    cur_type: str | None = None
    cur_props: dict[str, str] = {}

    for raw in preset_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if cur_type is None:
            if line.startswith("+"):
                m = re.match(r"^\+\s*([a-z_]+)\s*\{$", line)
                if m:
                    cur_type = m.group(1)
                    cur_props = {}
            else:
                m = re.match(r"^([a-z\-]+)\s*:\s*(.+)$", line)
                if m:
                    globals_map[m.group(1)] = m.group(2).strip().strip('"')
        else:
            if line == "}":
                components.append((cur_type, cur_props))
                cur_type = None
                cur_props = {}
            else:
                m = re.match(r"^([a-z_]+)\s*=\s*(.+)$", line)
                if m:
                    val = m.group(2).strip()
                    if val.startswith('"') and val.endswith('"'):
                        val = val[1:-1]
                    cur_props[m.group(1)] = val
    return globals_map, components


def draw_crop_bg(ctx: cairo.Context, bg_path: Path, w: int, h: int) -> None:
    bg = cairo.ImageSurface.create_from_png(str(bg_path))
    bw, bh = bg.get_width(), bg.get_height()
    scale = max(w / bw, h / bh)
    sw, sh = bw * scale, bh * scale
    ox = (w - sw) / 2.0
    oy = (h - sh) / 2.0
    ctx.save()
    ctx.translate(ox, oy)
    ctx.scale(scale, scale)
    ctx.set_source_surface(bg, 0, 0)
    ctx.paint()
    ctx.restore()


def draw_9slice(
    ctx: cairo.Context, pattern: str, x: int, y: int, w: int, h: int
) -> tuple[int, int, int, int]:
    parts = {}
    for name in ("nw", "n", "ne", "w", "c", "e", "sw", "s", "se"):
        parts[name] = cairo.ImageSurface.create_from_png(str(THEME / pattern.replace("*", name)))

    lw = parts["w"].get_width()
    rw = parts["e"].get_width()
    th = parts["n"].get_height()
    bh = parts["s"].get_height()
    cw = max(1, w - lw - rw)
    ch = max(1, h - th - bh)

    def blit(surf: cairo.ImageSurface, dx: int, dy: int, dw: int, dh: int) -> None:
        sw, sh = surf.get_width(), surf.get_height()
        if dw <= 0 or dh <= 0:
            return
        ctx.save()
        ctx.translate(dx, dy)
        ctx.scale(dw / sw, dh / sh)
        ctx.set_source_surface(surf, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_BILINEAR)
        ctx.rectangle(0, 0, sw, sh)
        ctx.fill()
        ctx.restore()

    blit(parts["nw"], x, y, lw, th)
    blit(parts["n"], x + lw, y, cw, th)
    blit(parts["ne"], x + lw + cw, y, rw, th)
    blit(parts["w"], x, y + th, lw, ch)
    blit(parts["c"], x + lw, y + th, cw, ch)
    blit(parts["e"], x + lw + cw, y + th, rw, ch)
    blit(parts["sw"], x, y + th + ch, lw, bh)
    blit(parts["s"], x + lw, y + th + ch, cw, bh)
    blit(parts["se"], x + lw + cw, y + th + ch, rw, bh)
    return lw, rw, th, bh


def hex_rgb(color: str) -> tuple[float, float, float]:
    c = color.lstrip("#")
    return tuple(int(c[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def create_synthetic_background(path: Path, w: int, h: int, variant: str) -> None:
    """Create a deterministic, clearly synthetic public-preview background."""
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    ctx = cairo.Context(surf)

    palettes = {
        "tokyo": ((0.055, 0.080, 0.150), (0.42, 0.44, 0.58), (0.92, 0.58, 0.54)),
        "sky": ((0.055, 0.095, 0.205), (0.34, 0.48, 0.68), (0.96, 0.70, 0.48)),
        "fallback": ((0.035, 0.045, 0.105), (0.16, 0.22, 0.42), (0.58, 0.48, 0.70)),
    }
    top, middle, horizon = palettes[variant]
    grad = cairo.LinearGradient(0, 0, 0, h)
    grad.add_color_stop_rgb(0.0, *top)
    grad.add_color_stop_rgb(0.58, *middle)
    grad.add_color_stop_rgb(1.0, *horizon)
    ctx.set_source(grad)
    ctx.paint()

    # Minimal geometric clouds, city skyline, or comet arcs; never a film frame.
    if variant == "tokyo":
        ctx.set_source_rgba(0.10, 0.12, 0.20, 0.70)
        buildings = ((0.62, 0.52, 0.09), (0.72, 0.38, 0.11), (0.84, 0.48, 0.07), (0.92, 0.43, 0.10))
        for bx, bh, bw in buildings:
            ctx.rectangle(bx * w, h * (1.0 - bh), bw * w, h * bh)
            ctx.fill()
    elif variant == "sky":
        ctx.set_source_rgba(0.78, 0.86, 0.98, 0.30)
        for i in range(9):
            cx = w * (0.18 + i * 0.085)
            cy = h * (0.22 + (i % 3) * 0.09)
            ctx.arc(cx, cy, w * 0.035, 0, 2 * math.pi)
            ctx.fill()
        ctx.set_line_width(max(2, w // 640))
        ctx.set_source_rgba(0.97, 0.78, 0.58, 0.65)
        ctx.move_to(w * 0.16, h * 0.82)
        ctx.curve_to(w * 0.38, h * 0.55, w * 0.58, h * 0.35, w * 0.82, h * 0.16)
        ctx.stroke()
    else:
        ctx.set_source_rgba(0.76, 0.68, 0.92, 0.16)
        ctx.arc(w * 0.82, h * 0.25, w * 0.12, 0, 2 * math.pi)
        ctx.fill()

    path.parent.mkdir(parents=True, exist_ok=True)
    surf.write_to_png(str(path))


def render_from_preset(
    preset_path: Path,
    bg_path: Path,
    out_path: Path,
    w: int,
    h: int,
    entries: list[tuple[str, str]],
    selected_idx: int = 0,
    timeout_sec: int = 7,
    timeout_max: int = 10,
) -> None:
    _globals, components = parse_preset(preset_path)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    draw_crop_bg(ctx, bg_path, w, h)

    for ctype, props in components:
        x = parse_dim(props.get("left", "0"), w)
        y = parse_dim(props.get("top", "0"), h)
        cw = parse_dim(props.get("width", "100%"), w)
        ch = parse_dim(props.get("height", "100%"), h)

        if ctype == "image":
            img = cairo.ImageSurface.create_from_png(str(THEME / props["file"]))
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(cw / img.get_width(), ch / img.get_height())
            ctx.set_source_surface(img, 0, 0)
            ctx.get_source().set_filter(cairo.FILTER_BEST)
            ctx.paint()
            ctx.restore()

        elif ctype == "boot_menu":
            lw, rw, th, bh = draw_9slice(ctx, props["menu_pixmap_style"], x, y, cw, ch)
            item_h = int(props.get("item_height", "42"))
            item_pad = int(props.get("item_padding", "14"))
            icon_sz = int(props.get("icon_width", "24"))
            icon_space = int(props.get("item_icon_space", "13"))
            item_spacing = int(props.get("item_spacing", "4"))
            item_col = hex_rgb(props.get("item_color", "#D6DDF0"))
            sel_col = hex_rgb(props.get("selected_item_color", "#FFFFFF"))

            inner_x, inner_y = x + lw, y + th
            inner_w, inner_h = cw - lw - rw, ch - th - bh
            max_vis = max(1, (inner_h - item_pad * 2 + item_spacing) // (item_h + item_spacing))
            show_sb = len(entries) > max_vis
            sb_res = 14 if show_sb else 0
            area_w = inner_w - sb_res - item_pad * 2

            for i, (icon_name, label) in enumerate(entries[:max_vis]):
                iy = inner_y + item_pad + i * (item_h + item_spacing)
                ix = inner_x + item_pad
                is_sel = i == selected_idx

                if is_sel:
                    draw_9slice(ctx, props["selected_item_pixmap_style"], ix - 4, iy, area_w + 8, item_h)

                ic_path = THEME / "icons" / f"{icon_name}.png"
                if ic_path.is_file():
                    ic = cairo.ImageSurface.create_from_png(str(ic_path))
                    ctx.save()
                    ctx.translate(ix + 10, iy + (item_h - icon_sz) / 2.0)
                    ctx.scale(icon_sz / ic.get_width(), icon_sz / ic.get_height())
                    ctx.set_source_surface(ic, 0, 0)
                    ctx.get_source().set_filter(cairo.FILTER_BEST)
                    ctx.paint()
                    ctx.restore()

                tx = ix + 10 + icon_sz + icon_space
                max_tw = area_w - (tx - ix) - 6
                ctx.save()
                ctx.rectangle(tx, iy, max_tw, item_h)
                ctx.clip()
                font_fam = "Noto Sans Medium" if is_sel else "Noto Sans"
                ctx.select_font_face(font_fam, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                ctx.set_source_rgb(*(sel_col if is_sel else item_col))
                ctx.set_font_size(19)
                ext = ctx.font_extents()
                ctx.move_to(tx, iy + (item_h + ext[0] - ext[1]) / 2.0)
                ctx.show_text(label)
                ctx.restore()

            if show_sb:
                sb_x = inner_x + inner_w - 13
                sb_y = inner_y + int(props.get("scrollbar_top_pad", "12"))
                sb_h = inner_h - int(props.get("scrollbar_top_pad", "12")) - int(props.get("scrollbar_bottom_pad", "12"))
                draw_9slice(ctx, props["scrollbar_frame"], sb_x, sb_y, 8, sb_h)
                thumb_h = max(32, int(sb_h * (max_vis / len(entries))))
                draw_9slice(ctx, props["scrollbar_thumb"], sb_x, sb_y, 8, thumb_h)

        elif ctype == "progress_bar":
            draw_9slice(ctx, props["bar_style"], x, y, cw, ch)
            frac = max(0.05, min(1.0, (timeout_max - timeout_sec) / float(timeout_max)))
            draw_9slice(ctx, props["highlight_style"], x, y, int(cw * frac), ch)

        elif ctype == "label":
            text = props.get("text", "")
            if props.get("id") == "__timeout__":
                text = text.replace("%d", str(timeout_sec))
            font_name = props.get("font", "Noto Sans Regular 14")
            size = int(font_name.split()[-1])
            fam = "Noto Sans Light" if "Light" in font_name else "Noto Sans"
            ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            ctx.set_font_size(size)
            ctx.set_source_rgb(*hex_rgb(props.get("color", "#B7C1DA")))
            ctx.move_to(x, y + size + 2)
            ctx.show_text(text)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    surf.write_to_png(str(out_path))
    print(f"Rendered {out_path} ({w}x{h})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a static Cairo mockup of the GRUB 2 theme.")
    parser.add_argument("--preset", type=Path, default=None, help="Specific theme.txt preset path")
    parser.add_argument("--background", type=Path, default=None, help="Specific PNG background path")
    parser.add_argument("--output", type=Path, default=None, help="Output PNG path")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--library", type=Path, default=None, help="Personal image library (default: theme/elements/Themes)")
    parser.add_argument("--image", default="", help="Image number or filename to preview; omit for interactive selection")
    parser.add_argument("--local", action="store_true", help="Render personal photographs into gitignored previews/local/")
    parser.add_argument("--output-dir", type=Path, default=None, help="Override the local preview destination")
    args = parser.parse_args()

    standard_entries = [
        ("arch", "Arch Linux"),
        ("submenu", "Advanced options for Arch Linux"),
        ("windows", "Windows Boot Manager"),
        ("fedora", "Fedora Linux 41 (Workstation Edition)"),
        ("ubuntu", "Ubuntu 24.04 LTS"),
        ("efi", "UEFI Firmware Settings"),
    ]

    if args.local:
        library = (args.library or (THEME / "elements" / "Themes")).expanduser()
        records = image_records(library)
        usable = [rec for rec in records if "error" not in rec]
        if not usable:
            print(f"No usable photographs found in {library}", file=sys.stderr)
            return

        spec = args.image
        if not spec:
            print("Available personal photographs:")
            for rec in usable:
                print(f"  {rec['index']}) {rec['name']} ({rec.get('width')}x{rec.get('height')})")
            if len(usable) == 1:
                spec = "1"
            elif sys.stdin.isatty():
                spec = input("Select photograph [1]: ").strip() or "1"
            else:
                spec = "1"

        try:
            selected = resolve_selection(spec, usable)
        except (KeyError, RuntimeError) as exc:
            print(f"Could not select photograph: {exc}", file=sys.stderr)
            return

        src = Path(str(selected["path"]))
        src_tag = hashlib.sha256(str(src.resolve()).encode("utf-8")).hexdigest()[:10]
        src_name = f"{src.stem}-{src_tag}"
        output_dir = (args.output_dir or (PREVIEWS / "local")).expanduser()
        output_dir.mkdir(parents=True, exist_ok=True)
        cfg = read_processing_config()
        for width, height in ((1920, 1080), (1280, 720)):
            processed = output_dir / f"{width}x{height}-{src_name}.png"
            process_image(src, processed, width, height, cfg["crop"], cfg["scrim"])

            preset_name = str(selected.get("preset", "tokyo"))
            preset = THEME / "presets" / f"{preset_name}.txt"
            if not preset.is_file():
                preset = THEME / "theme.txt"
            render_from_preset(preset, processed, output_dir / f"{width}x{height}-{src_name}-menu.png", width, height, standard_entries, selected_idx=1)

            long_entries = [
                ("debian", "Debian GNU/Linux 12 (bookworm) — Linux 6.1.0-28-amd64"),
                ("recovery", "Debian GNU/Linux, with Linux 6.1.0-28-amd64 (recovery mode)"),
                ("linuxmint", "Linux Mint 22 Wilma — Cinnamon Edition"),
                ("manjaro", "Manjaro Linux (Kernel: 6.12.4-1-MANJARO x64)"),
                ("windows", "Windows Boot Manager (on /dev/nvme0n1p1)"),
                ("efi", "UEFI Firmware Settings"),
            ]
            render_from_preset(preset, processed, output_dir / f"{width}x{height}-{src_name}-long.png", width, height, long_entries, selected_idx=3)

        print(f"Local personal previews saved under {output_dir}")
        return

    if args.output:
        preset = args.preset or (THEME / "theme.txt")
        bg = args.background or (THEME / "background.png")
        render_from_preset(preset, bg, args.output, args.width, args.height, standard_entries, selected_idx=0)
        return

    PREVIEWS.mkdir(parents=True, exist_ok=True)
    photos = discover_images(THEME / "elements" / "Themes")
    with tempfile.TemporaryDirectory(prefix="kimi-preview-") as td:
        temp = Path(td)
        if photos:
            fallback_source = photos[0]
            tokyo_source = photos[1] if len(photos) > 1 else photos[0]
            sky_source = photos[2] if len(photos) > 2 else photos[-1]
            cfg = read_processing_config()
            backgrounds = {
                "fallback": temp / "fallback.png",
                "tokyo": temp / "tokyo.png",
                "sky": temp / "sky.png",
            }
            for name, source in (
                ("fallback", fallback_source),
                ("tokyo", tokyo_source),
                ("sky", sky_source),
            ):
                process_image(
                    source,
                    backgrounds[name],
                    1920,
                    1080,
                    cfg["crop"],
                    cfg["scrim"],
                )
        else:
            backgrounds = {
                "fallback": temp / "fallback.png",
                "tokyo": temp / "tokyo.png",
                "sky": temp / "sky.png",
            }
            for variant, path in backgrounds.items():
                create_synthetic_background(path, 1920, 1080, variant)

        render_from_preset(THEME / "presets" / "fallback.txt", backgrounds["fallback"], PREVIEWS / "preview.png", 1920, 1080, standard_entries, selected_idx=0, timeout_sec=7)

        tokyo_1280 = temp / "tokyo-1280x720.png"
        if photos:
            process_image(
                tokyo_source,
                tokyo_1280,
                1280,
                720,
                cfg["crop"],
                cfg["scrim"],
            )
        else:
            create_synthetic_background(tokyo_1280, 1280, 720, "tokyo")
        render_from_preset(THEME / "presets" / "tokyo.txt", tokyo_1280, PREVIEWS / "preview-1280x720.png", 1280, 720, standard_entries, selected_idx=2, timeout_sec=4)
        render_from_preset(THEME / "presets" / "tokyo.txt", backgrounds["tokyo"], PREVIEWS / "preview-tokyo.png", 1920, 1080, standard_entries, selected_idx=1, timeout_sec=6)
        render_from_preset(THEME / "presets" / "sky.txt", backgrounds["sky"], PREVIEWS / "preview-sky.png", 1920, 1080, standard_entries, selected_idx=4, timeout_sec=6)
        render_from_preset(THEME / "presets" / "fallback.txt", backgrounds["fallback"], PREVIEWS / "preview-fallback.png", 1920, 1080, standard_entries, selected_idx=0, timeout_sec=7)

        long_entries = [
            ("debian", "Debian GNU/Linux 12 (bookworm) — Linux 6.1.0-28-amd64"),
            ("recovery", "Debian GNU/Linux, with Linux 6.1.0-28-amd64 (recovery mode)"),
            ("linuxmint", "Linux Mint 22 Wilma — Cinnamon Edition"),
            ("manjaro", "Manjaro Linux (Kernel: 6.12.4-1-MANJARO x64)"),
            ("opensuse", "openSUSE Tumbleweed (Snapshot 20261220, Btrfs)"),
            ("endeavouros", "EndeavourOS Linux (dracut initramfs)"),
            ("nixos", "NixOS 24.11 Vicuña (Generation 142)"),
            ("windows", "Windows Boot Manager (on /dev/nvme0n1p1)"),
            ("memtest", "Memory test (memtest86+x64.efi)"),
            ("efi", "UEFI Firmware Settings"),
            ("restart", "System Restart"),
            ("shutdown", "System Shutdown"),
        ]
        render_from_preset(THEME / "theme.txt", backgrounds["fallback"], PREVIEWS / "preview-long-names.png", 1920, 1080, long_entries, selected_idx=3, timeout_sec=5)


if __name__ == "__main__":
    main()
