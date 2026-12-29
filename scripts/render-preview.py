#!/usr/bin/env python3
"""Faithful Cairo preview renderer for the Kimi no Na wa GRUB theme.

Reads theme/theme.txt geometry and renders the ACTUAL assets (background.png,
elements/header.png, 9-slice styled boxes, icons/*.png) at multiple resolutions
and menu scenarios so layout, contrast, wrapping, and scrolling can be inspected
without rebooting.

NOTE: This is a static visual verification tool for preview generation, NOT a
bootloader replacement. For live GRUB VM testing, use grub2-theme-preview or QEMU
as documented in docs/COMPATIBILITY.md.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
import cairo

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "theme"
PREVIEWS = ROOT / "previews"
PREVIEWS.mkdir(parents=True, exist_ok=True)


def parse_dim(expr: str, total: int) -> int:
    expr = expr.strip()
    m = re.match(r"^(?:(-?\d+)%)?([+-]?\d+)?$", expr)
    if not m:
        raise ValueError(f"Unsupported dimension: {expr}")
    pct = int(m.group(1)) if m.group(1) else 0
    px = int(m.group(2)) if m.group(2) else 0
    return int(round(total * pct / 100.0)) + px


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
    """Render a GRUB 9-slice styled box and return (left_w, right_w, top_h, bot_h)."""
    parts = {}
    for name in ("nw", "n", "ne", "w", "c", "e", "sw", "s", "se"):
        p = THEME / pattern.replace("*", name)
        parts[name] = cairo.ImageSurface.create_from_png(str(p))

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
        pat = ctx.get_source()
        pat.set_filter(cairo.FILTER_BILINEAR)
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


def render_scene(
    out_path: Path,
    w: int,
    h: int,
    entries: list[tuple[str, str]],
    selected_idx: int = 0,
    timeout_sec: int = 7,
    timeout_max: int = 10,
) -> None:
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)

    # Background (crop scale method, centered)
    draw_crop_bg(ctx, THEME / "background.png", w, h)

    # Header image lockup (left=7%, top=9%, width=36%, height=12%)
    hx = parse_dim("7%", w)
    hy = parse_dim("9%", h)
    hw = parse_dim("36%", w)
    hh = parse_dim("12%", h)
    hdr = cairo.ImageSurface.create_from_png(str(THEME / "elements" / "header.png"))
    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(hw / hdr.get_width(), hh / hdr.get_height())
    ctx.set_source_surface(hdr, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_BEST)
    ctx.paint()
    ctx.restore()

    # Boot menu box (left=7%, top=24%, width=40%, height=51%)
    mx = parse_dim("7%", w)
    my = parse_dim("24%", h)
    mw = parse_dim("40%", w)
    mh = parse_dim("51%", h)
    lw, rw, th, bh = draw_9slice(ctx, "elements/menu_*.png", mx, my, mw, mh)

    item_h = 46
    item_pad = 16
    icon_sz = 24
    icon_space = 14
    item_spacing = 6

    inner_x = mx + lw
    inner_y = my + th
    inner_w = mw - lw - rw
    inner_h = mh - th - bh

    max_visible = max(1, (inner_h - item_pad * 2 + item_spacing) // (item_h + item_spacing))
    show_scrollbar = len(entries) > max_visible
    sb_reserve = 16 if show_scrollbar else 0

    entry_area_w = inner_w - sb_reserve - item_pad * 2
    visible = entries[:max_visible]

    for i, (icon_name, label) in enumerate(visible):
        iy = inner_y + item_pad + i * (item_h + item_spacing)
        ix = inner_x + item_pad
        is_sel = i == selected_idx

        if is_sel:
            draw_9slice(ctx, "elements/select_*.png", ix - 6, iy, entry_area_w + 12, item_h)

        # Icon
        icon_path = THEME / "icons" / f"{icon_name}.png"
        if icon_path.is_file():
            ic = cairo.ImageSurface.create_from_png(str(icon_path))
            ctx.save()
            ctx.translate(ix + 10, iy + (item_h - icon_sz) / 2.0)
            ctx.scale(icon_sz / ic.get_width(), icon_sz / ic.get_height())
            ctx.set_source_surface(ic, 0, 0)
            ctx.get_source().set_filter(cairo.FILTER_BEST)
            ctx.paint()
            ctx.restore()

        # Entry text (clipped neatly like GRUB's boot_menu)
        text_x = ix + 10 + icon_sz + icon_space
        max_text_w = entry_area_w - (text_x - ix) - 8
        ctx.save()
        ctx.rectangle(text_x, iy, max_text_w, item_h)
        ctx.clip()
        if is_sel:
            ctx.select_font_face("Noto Sans Medium", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            ctx.set_source_rgb(*hex_rgb("#FFFFFF"))
        else:
            ctx.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            ctx.set_source_rgb(*hex_rgb("#C8D2EE"))
        ctx.set_font_size(19)
        ext = ctx.font_extents()
        baseline = iy + (item_h + ext[0] - ext[1]) / 2.0
        ctx.move_to(text_x, baseline)
        ctx.show_text(label)
        ctx.restore()

    if show_scrollbar:
        sb_x = inner_x + inner_w - 16
        sb_y = inner_y + 12
        sb_h = inner_h - 24
        draw_9slice(ctx, "elements/scrollbar_frame_*.png", sb_x, sb_y, 10, sb_h)
        thumb_h = max(36, int(sb_h * (max_visible / len(entries))))
        draw_9slice(ctx, "elements/scrollbar_thumb_*.png", sb_x, sb_y, 10, thumb_h)

    # Progress bar (id="__timeout__")
    px = parse_dim("7%+2", w)
    py = parse_dim("79%", h)
    pw = parse_dim("40%-4", w)
    ph = 6
    draw_9slice(ctx, "elements/progress_bar_*.png", px, py, pw, ph)
    frac = max(0.05, min(1.0, (timeout_max - timeout_sec) / float(timeout_max)))
    draw_9slice(ctx, "elements/progress_hl_*.png", px, py, int(pw * frac), ph)

    # Dynamic countdown label
    lx = parse_dim("7%+2", w)
    ly = parse_dim("81%", h)
    ctx.select_font_face("Noto Sans Light", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(14)
    ctx.set_source_rgb(*hex_rgb("#9BA8CE"))
    ctx.move_to(lx, ly + 17)
    ctx.show_text(f"Booting default entry in {timeout_sec} seconds")

    # Quiet keybinding legend
    kx = parse_dim("7%+2", w)
    ky = parse_dim("91%", h)
    ctx.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(13)
    ctx.set_source_rgb(*hex_rgb("#8694BD"))
    ctx.move_to(kx, ky + 15)
    ctx.show_text("Up / Down  Select    ·    Enter  Boot    ·    e  Edit    ·    c  Console")

    surf.write_to_png(str(out_path))
    print(f"Rendered {out_path} ({w}x{h})")


def main() -> None:
    standard_entries = [
        ("arch", "Arch Linux"),
        ("submenu", "Advanced options for Arch Linux"),
        ("windows", "Windows Boot Manager"),
        ("fedora", "Fedora Linux 41 (Workstation Edition)"),
        ("ubuntu", "Ubuntu 24.04 LTS"),
        ("efi", "UEFI Firmware Settings"),
    ]
    render_scene(PREVIEWS / "preview.png", 1920, 1080, standard_entries, selected_idx=0, timeout_sec=7, timeout_max=10)
    render_scene(PREVIEWS / "preview-1280x720.png", 1280, 720, standard_entries, selected_idx=2, timeout_sec=4, timeout_max=10)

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
    render_scene(PREVIEWS / "preview-long-names.png", 1920, 1080, long_entries, selected_idx=3, timeout_sec=5, timeout_max=10)


if __name__ == "__main__":
    main()
