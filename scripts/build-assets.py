#!/usr/bin/env python3
"""Generate crisp, GRUB-compatible RGBA PNG UI assets for Kimi no Na wa theme.

Uses pycairo (no external network dependencies) to render:
- 9-slice styled boxes (menu glass frame, selection pill, progress bar,
  scrollbar track/thumb, and terminal window)
- Minimalist cinematic header lockup (header.png)
- Unified minimalist OS and firmware icons (48x48 RGBA, no symlinks)

All icons are original clean geometric interpretations suitable for redistribution.
"""

from __future__ import annotations

import math
from pathlib import Path
import cairo

ROOT = Path(__file__).resolve().parent.parent
ELEMENTS = ROOT / "theme" / "elements"
ICONS = ROOT / "theme" / "icons"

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
    """Slice a rendered ImageSurface into GRUB's 9-slice styled box PNGs."""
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
    """Whisper-subtle dark twilight glass panel behind the boot menu."""
    w, h, r = 64, 64, 14
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    # Outer soft ambient drop glow (keeps contrast calm without heavy card look)
    rounded_rect(ctx, 1, 1, w - 2, h - 2, r)
    grad = cairo.LinearGradient(0, 0, 0, h)
    grad.add_color_stop_rgba(0.0, 0.04, 0.06, 0.17, 0.42)
    grad.add_color_stop_rgba(1.0, 0.03, 0.05, 0.14, 0.36)
    ctx.set_source(grad)
    ctx.fill_preserve()

    # Hairline starlight glass rim
    border = cairo.LinearGradient(0, 0, w, h)
    border.add_color_stop_rgba(0.0, 0.85, 0.90, 1.00, 0.18)
    border.add_color_stop_rgba(0.5, 0.72, 0.78, 0.98, 0.10)
    border.add_color_stop_rgba(1.0, 0.92, 0.60, 0.75, 0.14)
    ctx.set_source(border)
    ctx.set_line_width(1.0)
    ctx.stroke()

    save_slice_set(surf, "menu", 16, 16, 16, 16)


def build_select_box() -> None:
    """Selected boot item pill: twilight rose/indigo tint + glowing left bar."""
    w, h, r = 96, 46, 8
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    # Translucent tinted pill gradient (left-to-right fade into calm sky)
    rounded_rect(ctx, 0.5, 1.0, w - 1.0, h - 2.0, r)
    grad = cairo.LinearGradient(0, 0, w, 0)
    grad.add_color_stop_rgba(0.00, 0.91, 0.44, 0.60, 0.25)  # twilight rose
    grad.add_color_stop_rgba(0.32, 0.46, 0.32, 0.68, 0.22)  # cosmic violet
    grad.add_color_stop_rgba(1.00, 0.16, 0.24, 0.52, 0.12)  # indigo fade
    ctx.set_source(grad)
    ctx.fill_preserve()

    # Delicate inner top-to-bottom specular rim
    rim = cairo.LinearGradient(0, 0, w, 0)
    rim.add_color_stop_rgba(0.0, 0.95, 0.62, 0.74, 0.40)
    rim.add_color_stop_rgba(0.5, 0.78, 0.88, 1.00, 0.20)
    rim.add_color_stop_rgba(1.0, 0.60, 0.70, 0.95, 0.08)
    ctx.set_source(rim)
    ctx.set_line_width(1.0)
    ctx.stroke()

    # Soft glow behind left vertical accent bar
    glow = cairo.LinearGradient(0, 0, 14, 0)
    glow.add_color_stop_rgba(0.0, 0.95, 0.50, 0.68, 0.30)
    glow.add_color_stop_rgba(1.0, 0.95, 0.50, 0.68, 0.00)
    ctx.save()
    rounded_rect(ctx, 0.5, 1.0, w - 1.0, h - 2.0, r)
    ctx.clip()
    ctx.set_source(glow)
    ctx.rectangle(0, 0, 14, h)
    ctx.fill()
    ctx.restore()

    # Crisp 3px braided-rose-to-comet-cyan left accent bar (inset cleanly from corner)
    bar = cairo.LinearGradient(0, 9, 0, h - 9)
    bar.add_color_stop_rgba(0.0, 0.78, 0.93, 1.00, 0.98)  # comet cyan
    bar.add_color_stop_rgba(0.5, 0.95, 0.55, 0.72, 0.98)  # twilight pink
    bar.add_color_stop_rgba(1.0, 0.84, 0.25, 0.35, 0.95)  # kumihimo crimson
    rounded_rect(ctx, 2.5, 9.0, 3.0, h - 18.0, 1.5)
    ctx.set_source(bar)
    ctx.fill()

    save_slice_set(surf, "select", 14, 10, 10, 10)


def build_progress_bar() -> None:
    """Slim 4px countdown track & luminous twilight comet fill."""
    w, h = 48, 6
    track = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(track)
    rounded_rect(ctx, 0, 1, w, 4, 2)
    ctx.set_source_rgba(0.80, 0.86, 1.00, 0.14)
    ctx.fill()
    save_slice_set(track, "progress_bar", 4, 4, 2, 2)

    hl = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(hl)
    # Soft outer glow halo
    rounded_rect(ctx, 0, 0, w, h, 3)
    halo = cairo.LinearGradient(0, 0, w, 0)
    halo.add_color_stop_rgba(0.00, 0.38, 0.30, 0.72, 0.28)
    halo.add_color_stop_rgba(0.75, 0.91, 0.44, 0.62, 0.38)
    halo.add_color_stop_rgba(1.00, 0.82, 0.95, 1.00, 0.55)
    ctx.set_source(halo)
    ctx.fill()

    # Core comet beam
    rounded_rect(ctx, 0, 1, w, 4, 2)
    grad = cairo.LinearGradient(0, 0, w, 0)
    grad.add_color_stop_rgba(0.00, 0.42, 0.34, 0.82, 0.92)
    grad.add_color_stop_rgba(0.62, 0.91, 0.44, 0.62, 0.96)
    grad.add_color_stop_rgba(0.92, 0.85, 0.94, 1.00, 1.00)
    grad.add_color_stop_rgba(1.00, 1.00, 1.00, 1.00, 1.00)
    ctx.set_source(grad)
    ctx.fill()
    save_slice_set(hl, "progress_hl", 4, 6, 2, 2)


def build_scrollbar() -> None:
    """Minimalist hairline scrollbar track & glowing thumb."""
    w, h = 10, 28
    frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(frame)
    rounded_rect(ctx, 3, 0, 4, h, 2)
    ctx.set_source_rgba(0.85, 0.90, 1.00, 0.10)
    ctx.fill()
    save_slice_set(frame, "scrollbar_frame", 3, 3, 4, 4)

    thumb = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(thumb)
    rounded_rect(ctx, 3, 0, 4, h, 2)
    grad = cairo.LinearGradient(0, 0, 0, h)
    grad.add_color_stop_rgba(0.0, 0.78, 0.92, 1.00, 0.65)
    grad.add_color_stop_rgba(1.0, 0.92, 0.50, 0.68, 0.62)
    ctx.set_source(grad)
    ctx.fill()
    save_slice_set(thumb, "scrollbar_thumb", 3, 3, 4, 4)


def build_terminal_box() -> None:
    """Readable semi-opaque dark navy glass box for GRUB console & edit views."""
    w, h, r = 64, 64, 10
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    rounded_rect(ctx, 0.5, 0.5, w - 1, h - 1, r)
    ctx.set_source_rgba(0.03, 0.045, 0.125, 0.88)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.76, 0.84, 1.00, 0.24)
    ctx.set_line_width(1.0)
    ctx.stroke()
    save_slice_set(surf, "terminal", 12, 12, 12, 12)


def draw_tracked_text(
    ctx: cairo.Context, text: str, x: float, y: float, tracking: float
) -> float:
    """Draw letter-spaced text cleanly using Cairo toy text API."""
    cx = x
    for ch in text:
        ext = ctx.text_extents(ch)
        ctx.move_to(cx, y)
        ctx.show_text(ch)
        cx += ext.x_advance + tracking
    return cx - x


def build_header() -> None:
    """Minimal cinematic title lockup (transparent PNG, razor-sharp typography)."""
    w, h = 760, 140
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    # Delicate dual comet arc sweeping subtly above/left of title
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    arc1 = cairo.LinearGradient(4, 24, 250, 8)
    arc1.add_color_stop_rgba(0.0, 0.78, 0.93, 1.00, 0.0)
    arc1.add_color_stop_rgba(0.55, 0.78, 0.93, 1.00, 0.55)
    arc1.add_color_stop_rgba(1.0, 0.95, 0.98, 1.00, 0.95)
    ctx.set_source(arc1)
    ctx.set_line_width(1.6)
    ctx.move_to(4, 24)
    ctx.curve_to(82, 6, 172, 10, 248, 22)
    ctx.stroke()

    arc2 = cairo.LinearGradient(28, 30, 248, 22)
    arc2.add_color_stop_rgba(0.0, 0.91, 0.44, 0.62, 0.0)
    arc2.add_color_stop_rgba(0.65, 0.91, 0.44, 0.62, 0.50)
    arc2.add_color_stop_rgba(1.0, 0.98, 0.80, 0.88, 0.85)
    ctx.set_source(arc2)
    ctx.set_line_width(1.0)
    ctx.move_to(28, 30)
    ctx.curve_to(102, 14, 178, 16, 246, 22)
    ctx.stroke()

    # Tiny glowing comet nucleus at arc tip
    radial = cairo.RadialGradient(248, 22, 0.5, 248, 22, 11)
    radial.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.98)
    radial.add_color_stop_rgba(0.3, 0.78, 0.93, 1.0, 0.55)
    radial.add_color_stop_rgba(1.0, 0.91, 0.44, 0.62, 0.0)
    ctx.set_source(radial)
    ctx.arc(248, 22, 11, 0, 2 * math.pi)
    ctx.fill()

    # Primary serif film-poster inspired title: KIMI NO NA WA
    ctx.select_font_face("Noto Serif", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(40)
    # Soft dark halo shadow for legibility across any crop
    ctx.set_source_rgba(0.02, 0.04, 0.12, 0.45)
    draw_tracked_text(ctx, "KIMI NO NA WA", 5, 81, 8.5)
    # Crisp starlight white title
    ctx.set_source_rgba(0.96, 0.97, 1.00, 0.98)
    title_w = draw_tracked_text(ctx, "KIMI NO NA WA", 4, 80, 8.5)

    # Hairline fading divider rule with tiny rose-crimson kumihimo diamond
    div_y = 97
    div = cairo.LinearGradient(4, div_y, max(420, title_w), div_y)
    div.add_color_stop_rgba(0.0, 0.91, 0.44, 0.62, 0.85)
    div.add_color_stop_rgba(0.25, 0.78, 0.90, 1.00, 0.55)
    div.add_color_stop_rgba(1.0, 0.78, 0.90, 1.00, 0.0)
    ctx.set_source(div)
    ctx.set_line_width(1.1)
    ctx.move_to(4, div_y)
    ctx.line_to(max(420, title_w), div_y)
    ctx.stroke()

    # Minimal 4-point diamond star accent at divider start
    ctx.save()
    ctx.translate(4, div_y)
    ctx.move_to(0, -4.5)
    ctx.line_to(4.5, 0)
    ctx.line_to(0, 4.5)
    ctx.line_to(-4.5, 0)
    ctx.close_path()
    ctx.set_source_rgba(0.95, 0.55, 0.72, 0.95)
    ctx.fill()
    ctx.restore()

    # Quiet tracked subtitle
    ctx.select_font_face("Noto Sans Light", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(14)
    ctx.set_source_rgba(0.76, 0.82, 0.96, 0.78)
    draw_tracked_text(ctx, "KATAWAREDOKI  ·  BOOTLOADER", 4, 121, 3.8)

    surf.write_to_png(str(ELEMENTS / "header.png"))


# ---------------------------------------------------------------------------
# Minimalist unified OS & firmware icon suite (48x48 RGBA, starlight palette)
# ---------------------------------------------------------------------------

STARLIGHT = (0.91, 0.94, 1.00, 0.94)
SOFT_ICE = (0.76, 0.91, 1.00, 0.94)
TWILIGHT_ROSE = (0.94, 0.52, 0.68, 0.95)
INDIGO_MUTED = (0.64, 0.72, 0.92, 0.86)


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
    c.set_source_rgba(*SOFT_ICE)
    c.move_to(24, 6)
    c.line_to(40, 41)
    c.curve_to(35, 38, 30, 36, 28, 35)
    c.curve_to(28, 30, 26.5, 27, 24, 27)
    c.curve_to(21.5, 27, 20, 30, 20, 35)
    c.curve_to(18, 36, 13, 38, 8, 41)
    c.close_path()
    c.fill()
    # Delicate notch highlight
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(18, 19)
    c.line_to(22.5, 22)
    c.line_to(16, 23.5)
    c.close_path()
    c.fill()
    save_icon(s, name)


def icon_manjaro() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    rounded_rect(c, 8, 8, 10, 32, 2)
    c.fill()
    rounded_rect(c, 8, 8, 20, 10, 2)
    c.fill()
    rounded_rect(c, 20, 20, 8, 20, 2)
    c.fill()
    rounded_rect(c, 30, 8, 10, 32, 2)
    c.fill()
    save_icon(s, "manjaro")


def icon_endeavouros() -> None:
    s, c = new_icon()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(26, 9)
    c.curve_to(34, 18, 40, 27, 40, 34)
    c.line_to(10, 34)
    c.curve_to(15, 25, 21, 16, 26, 9)
    c.close_path()
    c.fill()
    c.set_source_rgba(*SOFT_ICE)
    c.move_to(26, 9)
    c.curve_to(29, 20, 31, 28, 31, 34)
    c.line_to(12, 34)
    c.curve_to(16, 26, 21, 17, 26, 9)
    c.close_path()
    c.fill()
    c.set_line_width(2.6)
    c.set_source_rgba(*STARLIGHT)
    c.move_to(8, 37)
    c.curve_to(20, 41, 32, 39, 41, 34)
    c.stroke()
    save_icon(s, "endeavouros")


def icon_debian() -> None:
    s, c = new_icon()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.set_line_width(3.4)
    # Clean geometric spiral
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
    c.arc(24, 24, 13.5, 0, 2 * math.pi)
    c.stroke()
    # Three orbital node cutouts simulated by crisp dots with dark rings
    for deg in (-90, 30, 150):
        rad = math.radians(deg)
        nx = 24 + 13.5 * math.cos(rad)
        ny = 24 + 13.5 * math.sin(rad)
        c.set_operator(cairo.OPERATOR_CLEAR)
        c.arc(nx, ny, 5.4, 0, 2 * math.pi)
        c.fill()
        c.set_operator(cairo.OPERATOR_OVER)
        c.set_source_rgba(*TWILIGHT_ROSE)
        c.arc(nx, ny, 3.2, 0, 2 * math.pi)
        c.fill()
    save_icon(s, "ubuntu")


def icon_linuxmint() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(3.2)
    rounded_rect(c, 8, 9, 32, 30, 9)
    c.stroke()
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(3.2)
    c.move_to(16, 17)
    c.line_to(16, 29)
    c.arc_negative(21, 29, 5, math.pi, 0)
    c.line_to(26, 21)
    c.stroke()
    c.move_to(26, 23)
    c.arc(29.5, 23, 3.5, math.pi, 0)
    c.line_to(33, 31)
    c.stroke()
    save_icon(s, "linuxmint")


def icon_fedora() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(3.6)
    c.arc(24, 24, 15.5, 0, 2 * math.pi)
    c.stroke()
    # Stylized 'f' infinity loop
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(3.4)
    c.arc(28, 19, 4.5, math.pi, 0)
    c.stroke()
    c.move_to(23.5, 19)
    c.line_to(23.5, 29)
    c.arc(19, 29, 4.5, 0, math.pi)
    c.stroke()
    c.move_to(18, 24)
    c.line_to(29, 24)
    c.stroke()
    save_icon(s, "fedora")


def icon_opensuse() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(3.2)
    c.arc(24, 24, 15, 0, 2 * math.pi)
    c.stroke()
    c.set_source_rgba(*STARLIGHT)
    c.arc(29, 20, 4.5, 0, 2 * math.pi)
    c.stroke()
    c.arc(30.5, 19.5, 1.8, 0, 2 * math.pi)
    c.fill()
    c.move_to(11, 27)
    c.curve_to(18, 30, 26, 29, 36, 25)
    c.stroke()
    save_icon(s, "opensuse")


def icon_pop() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.arc(24, 24, 16, 0, 2 * math.pi)
    c.stroke_preserve()
    c.set_source_rgba(0.76, 0.91, 1.00, 0.16)
    c.fill()
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(3.2)
    c.move_to(17, 15)
    c.line_to(17, 29)
    c.move_to(17, 15)
    c.line_to(22, 15)
    c.arc(22, 19.5, 4.5, -math.pi / 2, math.pi / 2)
    c.line_to(17, 24)
    c.stroke()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(31, 15)
    c.line_to(30, 24)
    c.stroke()
    c.arc(29.8, 29.2, 2.0, 0, 2 * math.pi)
    c.fill()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(15, 34)
    c.line_to(33, 34)
    c.stroke()
    save_icon(s, "pop")


def icon_gentoo() -> None:
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(3.4)
    c.move_to(11, 35)
    c.curve_to(10, 20, 22, 9, 35, 14)
    c.curve_to(41, 17, 39, 26, 28, 33)
    c.curve_to(20, 38, 13, 39, 11, 35)
    c.close_path()
    c.stroke()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.arc(25, 22, 3.6, 0, 2 * math.pi)
    c.fill()
    save_icon(s, "gentoo")


def icon_nixos() -> None:
    s, c = new_icon()
    c.set_line_width(3.0)
    for i in range(6):
        ang = math.radians(i * 60)
        c.save()
        c.translate(24, 24)
        c.rotate(ang)
        c.set_source_rgba(*(SOFT_ICE if i % 2 == 0 else STARLIGHT))
        c.move_to(-12, -5)
        c.line_to(10, -5)
        c.line_to(14, -12)
        c.stroke()
        c.restore()
    save_icon(s, "nixos")


def icon_kali() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(2.8)
    c.move_to(10, 28)
    c.curve_to(16, 12, 30, 10, 38, 17)
    c.curve_to(30, 18, 25, 24, 25, 31)
    c.curve_to(28, 35, 33, 36, 37, 33)
    c.stroke()
    c.move_to(15, 20)
    c.curve_to(21, 16, 28, 16, 33, 21)
    c.stroke()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.arc(31, 14, 2.0, 0, 2 * math.pi)
    c.fill()
    save_icon(s, "kali")


def icon_linux(name: str = "linux") -> None:
    """Minimal geometric penguin/star emblem for generic Linux entries."""
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(2.8)
    c.save()
    c.translate(24, 25)
    c.scale(0.85, 1.05)
    c.arc(0, 0, 13, 0, 2 * math.pi)
    c.stroke()
    c.restore()
    # Head circle
    c.arc(24, 14, 7.5, 0, 2 * math.pi)
    c.fill()
    # Inner belly arc
    c.set_source_rgba(*SOFT_ICE)
    c.save()
    c.translate(24, 28)
    c.scale(0.75, 1.0)
    c.arc(0, 0, 8.5, 0, 2 * math.pi)
    c.fill()
    c.restore()
    # Tiny twilight beak accent
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.move_to(20.5, 16.5)
    c.line_to(27.5, 16.5)
    c.line_to(24, 20.5)
    c.close_path()
    c.fill()
    save_icon(s, name)


def icon_windows() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    # Clean crisp 4-pane minimalist Windows emblem
    rounded_rect(c, 9, 9, 13.5, 13.5, 2)
    c.fill()
    rounded_rect(c, 25.5, 9, 13.5, 13.5, 2)
    c.fill()
    rounded_rect(c, 9, 25.5, 13.5, 13.5, 2)
    c.fill()
    rounded_rect(c, 25.5, 25.5, 13.5, 13.5, 2)
    c.fill()
    save_icon(s, "windows")


def icon_efi(name: str = "efi") -> None:
    """Firmware microchip icon for UEFI/BIOS settings."""
    s, c = new_icon()
    c.set_source_rgba(*INDIGO_MUTED)
    c.set_line_width(2.4)
    rounded_rect(c, 13, 13, 22, 22, 4)
    c.stroke()
    c.set_source_rgba(*STARLIGHT)
    rounded_rect(c, 19, 19, 10, 10, 2)
    c.fill()
    # Pins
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
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.set_line_width(3.0)
    c.move_to(24, 8)
    c.line_to(38, 13.5)
    c.line_to(36, 28.5)
    c.curve_to(34, 34, 29.5, 38, 24, 40)
    c.curve_to(18.5, 38, 14, 34, 12, 28.5)
    c.line_to(10, 13.5)
    c.close_path()
    c.stroke()
    c.set_source_rgba(*STARLIGHT)
    c.set_line_width(3.0)
    c.move_to(24, 18); c.line_to(24, 30)
    c.move_to(18, 24); c.line_to(30, 24)
    c.stroke()
    save_icon(s, "recovery")


def icon_memtest() -> None:
    s, c = new_icon()
    c.set_source_rgba(*INDIGO_MUTED)
    c.set_line_width(2.6)
    rounded_rect(c, 8, 16, 32, 16, 3)
    c.stroke()
    c.set_source_rgba(*SOFT_ICE)
    for x in (13, 21, 29):
        rounded_rect(c, x, 20, 5, 8, 1)
        c.fill()
    c.set_source_rgba(*INDIGO_MUTED)
    for x in range(12, 37, 4):
        c.move_to(x, 32); c.line_to(x, 36)
    c.stroke()
    save_icon(s, "memtest")


def icon_submenu() -> None:
    s, c = new_icon()
    c.set_source_rgba(*INDIGO_MUTED)
    c.set_line_width(2.8)
    for y in (15, 24, 33):
        c.move_to(10, y)
        c.line_to(30, y)
    c.stroke()
    c.set_source_rgba(*SOFT_ICE)
    c.move_to(33, 19)
    c.line_to(39, 24)
    c.line_to(33, 29)
    c.stroke()
    save_icon(s, "submenu")


def icon_shutdown() -> None:
    s, c = new_icon()
    c.set_source_rgba(*TWILIGHT_ROSE)
    c.set_line_width(3.2)
    c.arc(24, 25, 13, -math.pi / 2 + 0.55, 3 * math.pi / 2 - 0.55)
    c.stroke()
    c.move_to(24, 9)
    c.line_to(24, 23)
    c.stroke()
    save_icon(s, "shutdown")


def icon_restart() -> None:
    s, c = new_icon()
    c.set_source_rgba(*SOFT_ICE)
    c.set_line_width(3.2)
    c.arc(24, 24, 13, 0.35, 1.85 * math.pi)
    c.stroke()
    c.move_to(31, 9)
    c.line_to(36.5, 14)
    c.line_to(30, 18.5)
    c.stroke()
    save_icon(s, "restart")


def icon_unknown() -> None:
    """Delicate 4-point twilight star icon for unrecognized/custom entries."""
    s, c = new_icon()
    c.set_source_rgba(*STARLIGHT)
    c.move_to(24, 7)
    c.curve_to(26, 20, 28, 22, 41, 24)
    c.curve_to(28, 26, 26, 28, 24, 41)
    c.curve_to(22, 28, 20, 26, 7, 24)
    c.curve_to(20, 22, 22, 20, 24, 7)
    c.close_path()
    c.fill()
    save_icon(s, "unknown")


def main() -> None:
    build_menu_box()
    build_select_box()
    build_progress_bar()
    build_scrollbar()
    build_terminal_box()
    build_header()

    # Build icons (real files, never symlinks, for FAT32/EFI compatibility)
    icon_arch("arch")
    icon_arch("archlinux")
    icon_manjaro()
    icon_endeavouros()
    icon_debian()
    icon_ubuntu()
    icon_linuxmint()
    icon_pop()
    icon_fedora()
    icon_opensuse()
    icon_gentoo()
    icon_nixos()
    icon_kali()
    icon_linux("linux")
    icon_linux("gnu-linux")
    icon_windows()
    icon_efi("efi")
    icon_efi("uefi")
    icon_efi("bios")
    icon_recovery()
    icon_memtest()
    icon_submenu()
    icon_shutdown()
    icon_restart()
    icon_unknown()

    print(f"Generated elements in {ELEMENTS}: {len(list(ELEMENTS.glob('*.png')))} PNGs")
    print(f"Generated icons in {ICONS}: {len(list(ICONS.glob('*.png')))} PNGs")


if __name__ == "__main__":
    main()
