#!/usr/bin/env python3
"""Generate crisp, minimalist GRUB 2 UI assets and non-AI fallback canvas.

Produces:
- Ultra-discreet 9-slice styled boxes for use over the bundled or user-provided
  film stills.
- Compact theatrical header lockup (elements/header.png).
- 25 unified minimalist OS & firmware icons (48x48 RGBA, zero symlinks).
- A clean, non-AI deterministic geometric twilight fallback canvas
  (theme/background.png) used ONLY when theme/elements/Themes/ is empty.

This script does not produce film frames; authorized stills are maintained
separately in theme/elements/Themes/.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
import cairo

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "theme"
ELEMENTS = THEME / "elements"
ICONS = THEME / "icons"

ELEMENTS.mkdir(parents=True, exist_ok=True)
ICONS.mkdir(parents=True, exist_ok=True)


def save_slice_set(
    surface: cairo.ImageSurface,
    prefix: str,
    left: int,
    right: int,
    top: int,
    bottom: int,
    out_dir: Path = ELEMENTS,
) -> None:
    w = surface.get_width()
    h = surface.get_height()
    cw = w - left - right
    ch = h - top - bottom
    assert cw > 0 and ch > 0, f"Invalid slice bounds for {prefix}"

    slices = {
        "nw": (0, 0, left, top),
        "n": (left, 0, cw, top),
        "ne": (left + cw, 0, right, top),
        "w": (0, top, left, ch),
        "c": (left, top, cw, ch),
        "e": (left + cw, top, right, ch),
        "sw": (0, top + ch, left, bottom),
        "s": (left, top + ch, cw, bottom),
        "se": (left + cw, top + ch, right, bottom),
    }

    for name, (sx, sy, sw, sh) in slices.items():
        if sw <= 0 or sh <= 0:
            continue
        dst = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh)
        ctx = cairo.Context(dst)
        ctx.set_source_surface(surface, -sx, -sy)
        ctx.paint()
        dst.write_to_png(str(out_dir / f"{prefix}_{name}.png"))


def rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def build_menu_box() -> None:
    """Subtle menu scrim that keeps the photo visible without a cast shadow."""
    w, h, r = 64, 64, 10
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    rounded_rect(ctx, 0.5, 0.5, w - 1, h - 1, r)
    grad = cairo.LinearGradient(0, 0, 0, h)
    grad.add_color_stop_rgba(0.0, 0.025, 0.035, 0.09, 0.42)
    grad.add_color_stop_rgba(1.0, 0.020, 0.030, 0.08, 0.38)
    ctx.set_source(grad)
    ctx.fill_preserve()

    # Extremely subtle single-pixel hairline edge
    ctx.set_source_rgba(0.92, 0.94, 1.00, 0.11)
    ctx.set_line_width(1.0)
    ctx.stroke()

    save_slice_set(surf, "menu", 12, 12, 12, 12)


def build_select_box() -> None:
    """Discreet cinema selection bar: soft translucent wash + 2px hairline indicator."""
    w, h, r = 96, 42, 6
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    rounded_rect(ctx, 0.5, 1.0, w - 1.0, h - 2.0, r)
    grad = cairo.LinearGradient(0, 0, w, 0)
    grad.add_color_stop_rgba(0.00, 0.96, 0.96, 1.00, 0.15)
    grad.add_color_stop_rgba(0.45, 0.88, 0.90, 0.98, 0.09)
    grad.add_color_stop_rgba(1.00, 0.80, 0.84, 0.96, 0.02)
    ctx.set_source(grad)
    ctx.fill()

    star = cairo.RadialGradient(3.25, 12.0, 0.2, 3.25, 12.0, 5.0)
    star.add_color_stop_rgba(0.0, 1.0, 0.96, 0.94, 0.68)
    star.add_color_stop_rgba(1.0, 0.92, 0.48, 0.62, 0.0)
    ctx.set_source(star)
    ctx.arc(3.25, 12.0, 5.0, 0, 2 * math.pi)
    ctx.fill()

    # A slim kumihimo-red thread culminates in a comet-like point of light.
    bar = cairo.LinearGradient(0, 8, 0, h - 8)
    bar.add_color_stop_rgba(0.00, 0.95, 0.96, 1.00, 0.96)  # starlight tip
    bar.add_color_stop_rgba(0.50, 0.92, 0.48, 0.62, 0.95)  # twilight rose
    bar.add_color_stop_rgba(1.00, 0.82, 0.28, 0.38, 0.90)  # subtle kumihimo red
    rounded_rect(ctx, 2.0, 9.0, 2.5, h - 18.0, 1.25)
    ctx.set_source(bar)
    ctx.fill()

    save_slice_set(surf, "select", 10, 8, 8, 8)


def build_progress_bar() -> None:
    """Quiet comet trail that advances with GRUB's native boot countdown."""
    w, h = 72, 8
    track = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(track)
    rounded_rect(ctx, 0, 3.0, w, 2.0, 1.0)
    ctx.set_source_rgba(1.0, 0.92, 0.94, 0.20)
    ctx.fill()
    save_slice_set(track, "progress_bar", 6, 6, 2, 2)

    hl = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(hl)
    halo = cairo.RadialGradient(w - 4.0, 4.0, 0.5, w - 4.0, 4.0, 5.0)
    halo.add_color_stop_rgba(0.0, 1.0, 0.93, 0.96, 0.55)
    halo.add_color_stop_rgba(1.0, 0.92, 0.48, 0.62, 0.0)
    ctx.set_source(halo)
    ctx.arc(w - 4.0, 4.0, 5.0, 0, 2 * math.pi)
    ctx.fill()

    rounded_rect(ctx, 0.0, 3.25, w - 5.0, 1.5, 0.75)
    trail = cairo.LinearGradient(0, 0, w - 5.0, 0)
    trail.add_color_stop_rgba(0.00, 0.82, 0.34, 0.48, 0.76)
    trail.add_color_stop_rgba(0.72, 0.93, 0.55, 0.66, 0.94)
    trail.add_color_stop_rgba(1.00, 1.00, 0.96, 0.96, 1.00)
    ctx.set_source(trail)
    ctx.fill()

    ctx.set_source_rgba(1.0, 0.98, 0.96, 0.98)
    ctx.arc(w - 4.0, 4.0, 1.8, 0, 2 * math.pi)
    ctx.fill()
    save_slice_set(hl, "progress_hl", 6, 6, 2, 2)


def build_scrollbar() -> None:
    """Barely-there 3px scrollbar track & starlight thumb."""
    w, h = 8, 28
    frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(frame)
    rounded_rect(ctx, 2.5, 0, 3, h, 1.5)
    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.10)
    ctx.fill()
    save_slice_set(frame, "scrollbar_frame", 2, 2, 4, 4)

    thumb = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(thumb)
    rounded_rect(ctx, 2.5, 0, 3, h, 1.5)
    ctx.set_source_rgba(0.92, 0.94, 1.00, 0.52)
    ctx.fill()
    save_slice_set(thumb, "scrollbar_thumb", 2, 2, 4, 4)


def build_terminal_box() -> None:
    """Clean high-contrast console window for GRUB command line ('c') & edit ('e')."""
    w, h, r = 64, 64, 8
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    rounded_rect(ctx, 0.5, 0.5, w - 1, h - 1, r)
    ctx.set_source_rgba(0.025, 0.035, 0.09, 0.90)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.90, 0.92, 1.00, 0.20)
    ctx.set_line_width(1.0)
    ctx.stroke()
    save_slice_set(surf, "terminal", 12, 12, 12, 12)


def draw_tracked_text(
    ctx: cairo.Context, text: str, x: float, y: float, tracking: float
) -> float:
    cx = x
    for ch in text:
        ext = ctx.text_extents(ch)
        ctx.move_to(cx, y)
        ctx.show_text(ch)
        cx += ext.x_advance + tracking
    return cx - x


def build_header() -> None:
    """Compact theatrical title lockup — discreet enough for real film stills."""
    w, h = 680, 108
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    # Whisper-thin single-stroke comet arc
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    arc = cairo.LinearGradient(4, 18, 200, 14)
    arc.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.0)
    arc.add_color_stop_rgba(0.7, 0.92, 0.62, 0.74, 0.55)
    arc.add_color_stop_rgba(1.0, 0.98, 0.99, 1.00, 0.95)
    ctx.set_source(arc)
    ctx.set_line_width(1.2)
    ctx.move_to(4, 18)
    ctx.curve_to(72, 6, 144, 8, 200, 16)
    ctx.stroke()

    radial = cairo.RadialGradient(200, 16, 0.4, 200, 16, 7.5)
    radial.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.98)
    radial.add_color_stop_rgba(0.4, 0.86, 0.92, 1.0, 0.42)
    radial.add_color_stop_rgba(1.0, 0.92, 0.52, 0.68, 0.0)
    ctx.set_source(radial)
    ctx.arc(200, 16, 7.5, 0, 2 * math.pi)
    ctx.fill()

    # Refined serif title (compact & dignified)
    ctx.select_font_face("Noto Serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(34)
    ctx.set_source_rgba(0.01, 0.02, 0.06, 0.58)
    draw_tracked_text(ctx, "KIMI NO NA WA", 5, 62, 7.8)
    ctx.set_source_rgba(0.97, 0.98, 1.00, 0.98)
    title_w = draw_tracked_text(ctx, "KIMI NO NA WA", 4, 61, 7.8)

    # Hairline rule
    div_y = 75
    div = cairo.LinearGradient(4, div_y, max(340, title_w), div_y)
    div.add_color_stop_rgba(0.0, 0.92, 0.48, 0.62, 0.85)
    div.add_color_stop_rgba(0.28, 0.92, 0.95, 1.00, 0.42)
    div.add_color_stop_rgba(1.0, 0.92, 0.95, 1.00, 0.0)
    ctx.set_source(div)
    ctx.set_line_width(1.0)
    ctx.move_to(4, div_y)
    ctx.line_to(max(340, title_w), div_y)
    ctx.stroke()

    # Minimal theatrical metadata line
    ctx.select_font_face("Noto Sans Light", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(12)
    ctx.set_source_rgba(0.01, 0.02, 0.06, 0.55)
    draw_tracked_text(ctx, "TOKYO  ·  KATAWAREDOKI  ·  BOOT", 5, 96, 3.2)
    ctx.set_source_rgba(0.88, 0.91, 0.98, 0.82)
    draw_tracked_text(ctx, "TOKYO  ·  KATAWAREDOKI  ·  BOOT", 4, 95, 3.2)

    surf.write_to_png(str(ELEMENTS / "header.png"))


def build_fallback_canvas() -> None:
    """Deterministic, non-AI minimalist celestial slate fallback (1920x1080 RGB).

    Used ONLY when theme/elements/Themes/ has no user stills. Intentionally
    minimal and abstract — never attempts to imitate a painting or film frame.
    """
    w, h = 1920, 1080
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    ctx = cairo.Context(surf)

    # Smooth vertical Katawaredoki twilight gradient (deep navy -> dusk violet)
    sky = cairo.LinearGradient(0, 0, 0, h)
    sky.add_color_stop_rgb(0.00, 0.024, 0.035, 0.086)  # #060916 midnight navy
    sky.add_color_stop_rgb(0.45, 0.047, 0.067, 0.149)  # #0C1126 deep indigo
    sky.add_color_stop_rgb(0.72, 0.106, 0.098, 0.216)  # #1B1937 twilight slate
    sky.add_color_stop_rgb(0.86, 0.180, 0.122, 0.235)  # #2E1F3C muted dusk violet
    sky.add_color_stop_rgb(1.00, 0.055, 0.047, 0.094)  # #0E0C18 dark ground
    ctx.set_source(sky)
    ctx.rectangle(0, 0, w, h)
    ctx.fill()

    # Subtle horizon atmospheric warmth on right-lower side
    warm = cairo.RadialGradient(w * 0.78, h * 0.88, 20, w * 0.78, h * 0.88, w * 0.52)
    warm.add_color_stop_rgba(0.0, 0.86, 0.44, 0.58, 0.16)
    warm.add_color_stop_rgba(0.5, 0.46, 0.30, 0.56, 0.07)
    warm.add_color_stop_rgba(1.0, 0.06, 0.08, 0.18, 0.00)
    ctx.set_source(warm)
    ctx.rectangle(0, 0, w, h)
    ctx.fill()

    # Deterministic starfield pinpoints (sparse, serene)
    rng = random.Random(20160826)  # Japan theatrical release date seed
    for _ in range(135):
        sx = rng.uniform(0, w)
        sy = rng.uniform(0, h * 0.82)
        sr = rng.choice([0.6, 0.8, 1.0, 1.2, 1.5])
        sa = rng.uniform(0.16, 0.68) * (1.0 - (sy / h) * 0.55)
        ctx.set_source_rgba(0.92, 0.95, 1.00, sa)
        ctx.arc(sx, sy, sr, 0, 2 * math.pi)
        ctx.fill()

    # Ultra-minimal geometric orbital/comet arc motif (right half, abstract)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.save()
    c_grad = cairo.LinearGradient(w * 0.52, h * 0.58, w * 0.92, h * 0.10)
    c_grad.add_color_stop_rgba(0.0, 0.92, 0.96, 1.00, 0.62)
    c_grad.add_color_stop_rgba(0.35, 0.78, 0.88, 1.00, 0.24)
    c_grad.add_color_stop_rgba(1.0, 0.92, 0.52, 0.68, 0.00)
    ctx.set_source(c_grad)
    ctx.set_line_width(1.6)
    ctx.move_to(w * 0.54, h * 0.54)
    ctx.curve_to(w * 0.66, h * 0.36, w * 0.79, h * 0.22, w * 0.95, h * 0.06)
    ctx.stroke()

    # Faint secondary split trajectory
    c_grad2 = cairo.LinearGradient(w * 0.61, h * 0.59, w * 0.92, h * 0.16)
    c_grad2.add_color_stop_rgba(0.0, 0.94, 0.52, 0.66, 0.52)
    c_grad2.add_color_stop_rgba(0.45, 0.92, 0.52, 0.68, 0.16)
    c_grad2.add_color_stop_rgba(1.0, 0.92, 0.52, 0.68, 0.00)
    ctx.set_source(c_grad2)
    ctx.set_line_width(1.0)
    ctx.move_to(w * 0.62, h * 0.57)
    ctx.curve_to(w * 0.70, h * 0.42, w * 0.80, h * 0.26, w * 0.93, h * 0.12)
    ctx.stroke()

    # Crisp minimal star points at both tips
    for (tx, ty, col) in [
        (w * 0.54, h * 0.54, (0.86, 0.94, 1.0)),
        (w * 0.62, h * 0.57, (0.95, 0.60, 0.74)),
    ]:
        glow = cairo.RadialGradient(tx, ty, 0.5, tx, ty, 22)
        glow.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.85)
        glow.add_color_stop_rgba(0.25, col[0], col[1], col[2], 0.32)
        glow.add_color_stop_rgba(1.0, col[0], col[1], col[2], 0.0)
        ctx.set_source(glow)
        ctx.arc(tx, ty, 22, 0, 2 * math.pi)
        ctx.fill()
    ctx.restore()

    # Delicate architectural horizon line & coordinate note (explicit fallback indicator)
    ctx.set_source_rgba(0.92, 0.94, 1.00, 0.08)
    ctx.set_line_width(1.0)
    ctx.move_to(0, h * 0.86)
    ctx.line_to(w, h * 0.86)
    ctx.stroke()

    ctx.select_font_face("Liberation Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(12)
    ctx.set_source_rgba(0.76, 0.82, 0.95, 0.26)
    draw_tracked_text(
        ctx,
        "35.6895 N   139.6917 E   ·   FALLBACK SLATE   ·   SEE LOCAL-ASSETS/README.MD",
        w * 0.54,
        h * 0.89,
        1.8,
    )

    tmp_path = THEME / ".fallback_tmp.png"
    surf.write_to_png(str(tmp_path))

    # Convert to strict opaque RGB PNG (color_type=2) for GRUB framebuffer speed
    import subprocess
    out_path = THEME / "background.png"
    subprocess.run(
        [
            "magick",
            str(tmp_path),
            "-alpha",
            "off",
            "-strip",
            "-colorspace",
            "sRGB",
            "-define",
            "png:color-type=2",
            "-define",
            "png:compression-level=9",
            str(out_path),
        ],
        check=True,
    )
    tmp_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Minimalist unified OS & firmware icon suite (48x48 RGBA, starlight palette)
# ---------------------------------------------------------------------------

STARLIGHT = (0.93, 0.95, 1.00, 0.94)
SOFT_ICE = (0.80, 0.90, 1.00, 0.94)
TWILIGHT_ROSE = (0.94, 0.54, 0.68, 0.95)
INDIGO_MUTED = (0.72, 0.78, 0.92, 0.86)


def new_icon() -> tuple[cairo.ImageSurface, cairo.Context]:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 48, 48)
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    return surf, ctx


def save_icon(surf: cairo.ImageSurface, name: str) -> None:
    surf.write_to_png(str(ICONS / f"{name}.png"))


def icon_arch(name: str = "arch") -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(24, 6)
    c.line_to(40, 41)
    c.curve_to(35, 38, 30, 36, 28, 35)
    c.curve_to(28, 30, 26.5, 27, 24, 27)
    c.curve_to(21.5, 27, 20, 30, 20, 35)
    c.curve_to(18, 36, 13, 38, 8, 41)
    c.close_path()
    c.fill()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(18, 19)
    c.line_to(22.5, 22)
    c.line_to(16, 23.5)
    c.close_path()
    c.fill()
    save_icon(s, name)


def icon_manjaro() -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    rounded_rect(c, 8, 8, 10, 32, 2); c.fill()
    rounded_rect(c, 8, 8, 20, 10, 2); c.fill()
    rounded_rect(c, 20, 20, 8, 20, 2); c.fill()
    rounded_rect(c, 30, 8, 10, 32, 2); c.fill()
    save_icon(s, "manjaro")


def icon_endeavouros() -> None:
    s, c = new_icon()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(26, 9); c.curve_to(34, 18, 40, 27, 40, 34); c.line_to(10, 34)
    c.curve_to(15, 25, 21, 16, 26, 9); c.close_path(); c.fill()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(26, 9); c.curve_to(29, 20, 31, 28, 31, 34); c.line_to(12, 34)
    c.curve_to(16, 26, 21, 17, 26, 9); c.close_path(); c.fill()
    c.set_line_width(2.6)
    c.move_to(8, 37); c.curve_to(20, 41, 32, 39, 41, 34); c.stroke()
    save_icon(s, "endeavouros")


def icon_debian() -> None:
    s, c = new_icon()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.set_line_width(3.4)
    pts = []
    for i in range(60):
        t = i / 59.0
        ang = -0.7 + t * 2.55 * math.pi
        rad = 18.0 * (1.0 - 0.72 * t)
        pts.append((24 + rad * math.cos(ang), 23 + rad * math.sin(ang)))
    c.move_to(*pts[0])
    for px, py in pts[1:]:
        c.line_to(px, py)
    c.stroke()
    save_icon(s, "debian")


def icon_ubuntu() -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(4.2)
    c.arc(24, 24, 13.5, 0, 2 * math.pi); c.stroke()
    for deg in (-90, 30, 150):
        rad = math.radians(deg)
        nx, ny = 24 + 13.5 * math.cos(rad), 24 + 13.5 * math.sin(rad)
        c.set_operator(cairo.OPERATOR_CLEAR)
        c.arc(nx, ny, 5.4, 0, 2 * math.pi); c.fill()
        c.set_operator(cairo.OPERATOR_OVER)
        c.set_source_rgba(*TWILIGHT_ROSE)
        c.arc(nx, ny, 3.2, 0, 2 * math.pi); c.fill()
    save_icon(s, "ubuntu")


def icon_linuxmint() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(3.2)
    rounded_rect(c, 8, 9, 32, 30, 9); c.stroke()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(16, 17); c.line_to(16, 29)
    c.arc_negative(21, 29, 5, math.pi, 0); c.line_to(26, 21); c.stroke()
    c.move_to(26, 23); c.arc(29.5, 23, 3.5, math.pi, 0); c.line_to(33, 31); c.stroke()
    save_icon(s, "linuxmint")


def icon_fedora() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(3.6)
    c.arc(24, 24, 15.5, 0, 2 * math.pi); c.stroke()
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(3.4)
    c.arc(28, 19, 4.5, math.pi, 0); c.stroke()
    c.move_to(23.5, 19); c.line_to(23.5, 29)
    c.arc(19, 29, 4.5, 0, math.pi); c.stroke()
    c.move_to(18, 24); c.line_to(29, 24); c.stroke()
    save_icon(s, "fedora")


def icon_opensuse() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(3.2)
    c.arc(24, 24, 15, 0, 2 * math.pi); c.stroke()
    c.set_source_rgba(*STARLIGHT)
    c.arc(29, 20, 4.5, 0, 2 * math.pi); c.stroke()
    c.arc(30.5, 19.5, 1.8, 0, 2 * math.pi); c.fill()
    c.move_to(11, 27); c.curve_to(18, 30, 26, 29, 36, 25); c.stroke()
    save_icon(s, "opensuse")


def icon_pop() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.arc(24, 24, 16, 0, 2 * math.pi); c.stroke_preserve()
    c.set_source_rgba(0.80, 0.90, 1.00, 0.14); c.fill()
    c.set_source_rgba(*STARLIGHT); c.set_line_width(3.2)
    c.move_to(17, 15); c.line_to(17, 29)
    c.move_to(17, 15); c.line_to(22, 15)
    c.arc(22, 19.5, 4.5, -math.pi / 2, math.pi / 2); c.line_to(17, 24); c.stroke()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(31, 15); c.line_to(30, 24); c.stroke()
    c.arc(29.8, 29.2, 2.0, 0, 2 * math.pi); c.fill()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(15, 34); c.line_to(33, 34); c.stroke()
    save_icon(s, "pop")


def icon_gentoo() -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT); c.set_line_width(3.4)
    c.move_to(11, 35); c.curve_to(10, 20, 22, 9, 35, 14)
    c.curve_to(41, 17, 39, 26, 28, 33); c.curve_to(20, 38, 13, 39, 11, 35)
    c.close_path(); c.stroke()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.arc(25, 22, 3.6, 0, 2 * math.pi); c.fill()
    save_icon(s, "gentoo")


def icon_nixos() -> None:
    s, c = new_icon()
    c.set_line_width(3.0)
    for i in range(6):
        c.save(); c.translate(24, 24); c.rotate(math.radians(i * 60))
        c.set_source_rgba(*(SOFT_ICE if i % 2 == 0 else STARLIGHT))
        c.move_to(-12, -5); c.line_to(10, -5); c.line_to(14, -12); c.stroke()
        c.restore()
    save_icon(s, "nixos")


def icon_kali() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE); c.set_line_width(2.8)
    c.move_to(10, 28); c.curve_to(16, 12, 30, 10, 38, 17)
    c.curve_to(30, 18, 25, 24, 25, 31); c.curve_to(28, 35, 33, 36, 37, 33); c.stroke()
    c.move_to(15, 20); c.curve_to(21, 16, 28, 16, 33, 21); c.stroke()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.arc(31, 14, 2.0, 0, 2 * math.pi); c.fill()
    save_icon(s, "kali")


def icon_linux(name: str = "linux") -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT); c.set_line_width(2.8)
    c.save(); c.translate(24, 25); c.scale(0.85, 1.05)
    c.arc(0, 0, 13, 0, 2 * math.pi); c.stroke(); c.restore()
    c.arc(24, 14, 7.5, 0, 2 * math.pi); c.fill()
    c.set_source_rgba(*SOFT_ICE)
    c.save(); c.translate(24, 28); c.scale(0.75, 1.0)
    c.arc(0, 0, 8.5, 0, 2 * math.pi); c.fill(); c.restore()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(20.5, 16.5); c.line_to(27.5, 16.5); c.line_to(24, 20.5); c.close_path(); c.fill()
    save_icon(s, name)


def icon_windows() -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    for x, y in ((9, 9), (25.5, 9), (9, 25.5), (25.5, 25.5)):
        rounded_rect(c, x, y, 13.5, 13.5, 2); c.fill()
    save_icon(s, "windows")


def icon_efi(name: str = "efi") -> None:
    s, c = new_icon()
    c.set_source_rgba(*INDIGO_MUTED); c.set_line_width(2.4)
    rounded_rect(c, 13, 13, 22, 22, 4); c.stroke()
    c.set_source_rgba(*STARLIGHT)
    rounded_rect(c, 19, 19, 10, 10, 2); c.fill()
    c.set_source_rgba(*INDIGO_MUTED)
    for off in (18, 24, 30):
        c.move_to(off, 7); c.line_to(off, 13)
        c.move_to(off, 35); c.line_to(off, 41)
        c.move_to(7, off); c.line_to(13, off)
        c.move_to(35, off); c.line_to(41, off)
    c.stroke()
    save_icon(s, name)


def icon_recovery() -> None:
    s, c = new_icon()
    c.set_source_rgba(*TWILIGHT_ROSE); c.set_line_width(3.0)
    c.move_to(24, 8); c.line_to(38, 13.5); c.line_to(36, 28.5)
    c.curve_to(34, 34, 29.5, 38, 24, 40); c.curve_to(18.5, 38, 14, 34, 12, 28.5)
    c.line_to(10, 13.5); c.close_path(); c.stroke()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(24, 18); c.line_to(24, 30); c.move_to(18, 24); c.line_to(30, 24); c.stroke()
    save_icon(s, "recovery")


def icon_memtest() -> None:
    s, c = new_icon()
    c.set_source_rgba(*INDIGO_MUTED); c.set_line_width(2.6)
    rounded_rect(c, 8, 16, 32, 16, 3); c.stroke()
    c.set_source_rgba(*SOFT_ICE)
    for x in (13, 21, 29):
        rounded_rect(c, x, 20, 5, 8, 1); c.fill()
    c.set_source_rgba(*INDIGO_MUTED)
    for x in range(12, 37, 4):
        c.move_to(x, 32); c.line_to(x, 36)
    c.stroke()
    save_icon(s, "memtest")


def icon_submenu() -> None:
    s, c = new_icon()
    c.set_source_rgba(*INDIGO_MUTED); c.set_line_width(2.8)
    for y in (15, 24, 33):
        c.move_to(10, y); c.line_to(30, y)
    c.stroke()
    c.set_source_rgba(*SOFT_ICE)
    c.move_to(33, 19); c.line_to(39, 24); c.line_to(33, 29); c.stroke()
    save_icon(s, "submenu")


def icon_shutdown() -> None:
    s, c = new_icon()
    c.set_source_rgba(*TWILIGHT_ROSE); c.set_line_width(3.2)
    c.arc(24, 25, 13, -math.pi / 2 + 0.55, 3 * math.pi / 2 - 0.55); c.stroke()
    c.move_to(24, 9); c.line_to(24, 23); c.stroke()
    save_icon(s, "shutdown")


def icon_restart() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE); c.set_line_width(3.2)
    c.arc(24, 24, 13, 0.35, 1.85 * math.pi); c.stroke()
    c.move_to(31, 9); c.line_to(36.5, 14); c.line_to(30, 18.5); c.stroke()
    save_icon(s, "restart")


def icon_unknown() -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(24, 7); c.curve_to(26, 20, 28, 22, 41, 24)
    c.curve_to(28, 26, 26, 28, 24, 41); c.curve_to(22, 28, 20, 26, 7, 24)
    c.curve_to(20, 22, 22, 20, 24, 7); c.close_path(); c.fill()
    save_icon(s, "unknown")


def main() -> None:
    build_menu_box()
    build_select_box()
    build_progress_bar()
    build_scrollbar()
    build_terminal_box()
    build_header()
    build_fallback_canvas()

    icon_arch("arch"); icon_arch("archlinux"); icon_manjaro(); icon_endeavouros()
    icon_debian(); icon_ubuntu(); icon_linuxmint(); icon_pop(); icon_fedora()
    icon_opensuse(); icon_gentoo(); icon_nixos(); icon_kali()
    icon_linux("linux"); icon_linux("gnu-linux")
    icon_windows()
    icon_efi("efi"); icon_efi("uefi"); icon_efi("bios")
    icon_recovery(); icon_memtest(); icon_submenu()
    icon_shutdown(); icon_restart(); icon_unknown()

    print(f"Generated elements: {len(list(ELEMENTS.glob('*.png')))} PNGs")
    print(f"Generated icons:    {len(list(ICONS.glob('*.png')))} PNGs")
    print(f"Generated fallback: {THEME / 'background.png'}")


if __name__ == "__main__":
    main()
