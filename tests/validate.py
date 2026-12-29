#!/usr/bin/env python3
"""Comprehensive static & integration validation suite for Kimi no Na wa GRUB theme.

Validates:
1. theme.txt syntax, integer percentages, global/component properties
2. Every referenced asset (desktop-image, header, 9-slice pixmap sets, icons)
3. PFF2 bitmap font headers & exact NAME matching against theme.txt
4. Zero symlinks in theme/ (FAT32/ESP safety)
5. Background image format (opaque RGB PNG, no alpha channel)
6. Bash script syntax (bash -n)
7. Isolated mock-root end-to-end lifecycle tests:
   - check-system.sh
   - install.sh (dry-run & full install)
   - idempotent re-install (preserves original pre-install GRUB_THEME)
   - install preserves unrelated /etc/default/grub edits
   - uninstall.sh removes only project files & restores previous theme
   - restore.sh verifies SHA-256 and refuses corrupted backups
   - Fedora-style EFI stub wrapper detection (/boot/grub2/grub.cfg)
   - Debian/Ubuntu/Mint-style /boot/grub/ layout
   - Personal image library discovery, JPEG→PNG conversion, and install selection
"""

from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THEME = ROOT / "theme"
SCRIPTS = ROOT / "scripts"

VALID_GLOBAL_KEYS = {
    "title-text",
    "title-font",
    "title-color",
    "message-font",
    "message-color",
    "message-bg-color",
    "desktop-image",
    "desktop-image-scale-method",
    "desktop-image-h-align",
    "desktop-image-v-align",
    "desktop-color",
    "terminal-font",
    "terminal-box",
    "terminal-border",
    "terminal-left",
    "terminal-top",
    "terminal-width",
    "terminal-height",
}

VALID_COMPONENTS = {
    "label",
    "image",
    "progress_bar",
    "circular_progress",
    "boot_menu",
    "canvas",
    "hbox",
    "vbox",
}

VALID_COMMON_PROPS = {"left", "top", "width", "height", "id"}
VALID_COMPONENT_PROPS = {
    "label": VALID_COMMON_PROPS | {"text", "font", "color", "align", "visible"},
    "image": VALID_COMMON_PROPS | {"file"},
    "progress_bar": VALID_COMMON_PROPS
    | {
        "fg_color",
        "bg_color",
        "border_color",
        "text_color",
        "bar_style",
        "highlight_style",
        "highlight_overlay",
        "font",
        "text",
    },
    "boot_menu": VALID_COMMON_PROPS
    | {
        "item_font",
        "selected_item_font",
        "item_color",
        "selected_item_color",
        "icon_width",
        "icon_height",
        "item_height",
        "item_padding",
        "item_icon_space",
        "item_spacing",
        "menu_pixmap_style",
        "item_pixmap_style",
        "selected_item_pixmap_style",
        "scrollbar",
        "scrollbar_frame",
        "scrollbar_thumb",
        "scrollbar_thumb_overlay",
        "scrollbar_slice",
        "scrollbar_left_pad",
        "scrollbar_right_pad",
        "scrollbar_top_pad",
        "scrollbar_bottom_pad",
        "visible",
    },
}

DIM_RE = re.compile(r"^(-?\d+%)?([+-]?\d+)?$")
COLOR_RE = re.compile(r"^(#[0-9A-Fa-f]{3}|#[0-9A-Fa-f]{6}|\d{1,3},\s*\d{1,3},\s*\d{1,3}|[a-z]+)$")
SLICE_NAMES = ("nw", "n", "ne", "w", "c", "e", "sw", "s", "se")


def read_pf2_name(path: Path) -> str:
    data = path.read_bytes()
    i = 0
    while i + 8 <= len(data):
        tag = data[i : i + 4]
        length = struct.unpack(">I", data[i + 4 : i + 8])[0]
        if tag == b"NAME":
            return data[i + 8 : i + 8 + length].rstrip(b"\x00").decode("utf-8")
        i += 8 + length
    raise AssertionError(f"No NAME section in PFF2 font: {path}")


def check_9slice(pattern: str) -> None:
    assert "*" in pattern, f"Expected wildcard in styled box pattern: {pattern}"
    for sl in SLICE_NAMES:
        p = THEME / pattern.replace("*", sl)
        assert p.is_file(), f"Missing 9-slice asset: {p}"


def parse_theme(theme_file: Path | None = None) -> tuple[dict[str, str], list[tuple[str, dict[str, str]]]]:
    target = theme_file or (THEME / "theme.txt")
    text = target.read_text(encoding="utf-8")
    globals_map: dict[str, str] = {}
    components: list[tuple[str, dict[str, str]]] = []

    current_type: str | None = None
    current_props: dict[str, str] = {}

    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if current_type is None:
            if line.startswith("+"):
                m = re.match(r"^\+\s*([a-z_]+)\s*\{$", line)
                assert m, f"Line {lineno}: invalid component header: {line}"
                ctype = m.group(1)
                assert ctype in VALID_COMPONENTS, f"Line {lineno}: unknown component '{ctype}'"
                current_type = ctype
                current_props = {}
            else:
                m = re.match(r"^([a-z\-]+)\s*:\s*(.+)$", line)
                assert m, f"Line {lineno}: invalid global property: {line}"
                key, val = m.group(1), m.group(2).strip().strip('"')
                assert key in VALID_GLOBAL_KEYS, f"Line {lineno}: unknown global key '{key}'"
                globals_map[key] = val
        else:
            if line == "}":
                components.append((current_type, current_props))
                current_type = None
                current_props = {}
            else:
                m = re.match(r"^([a-z_]+)\s*=\s*(.+)$", line)
                assert m, f"Line {lineno}: invalid component property: {line}"
                key, val = m.group(1), m.group(2).strip()
                if val.startswith('"') and val.endswith('"'):
                    val = val[1:-1]
                allowed = VALID_COMPONENT_PROPS.get(current_type, VALID_COMMON_PROPS)
                assert key in allowed, f"Line {lineno}: unknown property '{key}' on {current_type}"
                current_props[key] = val

    assert current_type is None, "Unclosed component block in theme.txt"
    return globals_map, components


def validate_theme_and_assets() -> None:
    print("[TEST] Validating theme.txt, scene presets, dimensions, fonts, and assets...")
    preset_files = [THEME / "theme.txt"] + sorted((THEME / "presets").glob("*.txt"))
    assert len(preset_files) >= 3, "Expected default theme.txt plus presets (tokyo, sky, fallback)"

    pf2_files = sorted(THEME.glob("*.pf2"))
    assert pf2_files, "No .pf2 fonts directly in theme/ root!"
    font_names = {read_pf2_name(f) for f in pf2_files}
    print(f"       Loaded {len(font_names)} PFF2 fonts: {sorted(font_names)}")

    for pf in preset_files:
        globals_map, components = parse_theme(pf)
        for k in ("title-font", "terminal-font"):
            if k in globals_map:
                assert globals_map[k] in font_names, f"{pf.name}: font '{globals_map[k]}' not found"
        for k in ("title-color", "desktop-color"):
            if k in globals_map:
                assert COLOR_RE.match(globals_map[k]), f"{pf.name}: invalid color '{globals_map[k]}'"
        assert "desktop-image" in globals_map, f"{pf.name}: missing desktop-image"
        bg_path = THEME / globals_map["desktop-image"]
        assert bg_path.is_file(), f"{pf.name}: missing desktop-image {bg_path}"
        header = bg_path.read_bytes()[:26]
        assert header[:8] == b"\x89PNG\r\n\x1a\n", f"{bg_path} is not a valid PNG"
        assert header[25] == 2, f"Expected opaque RGB PNG (color_type=2), got {header[25]}"
        if "terminal-box" in globals_map:
            check_9slice(globals_map["terminal-box"])
        for k in ("terminal-left", "terminal-top", "terminal-width", "terminal-height"):
            if k in globals_map:
                assert DIM_RE.match(globals_map[k]), f"{pf.name}: non-integer dim '{globals_map[k]}'"

        timeout_ids = []
        has_boot_menu = False
        for ctype, props in components:
            if ctype == "boot_menu":
                has_boot_menu = True
            if props.get("id") == "__timeout__":
                timeout_ids.append(ctype)
            for dim_key in ("left", "top", "width", "height"):
                if dim_key in props:
                    assert DIM_RE.match(props[dim_key]), (
                        f"{pf.name}: non-integer dim {dim_key}='{props[dim_key]}' on {ctype}"
                    )
            for font_key in ("font", "item_font", "selected_item_font"):
                if font_key in props and props[font_key] != "inherit":
                    assert props[font_key] in font_names, (
                        f"{pf.name}: font '{props[font_key]}' missing from theme/*.pf2"
                    )
            for col_key in ("color", "item_color", "selected_item_color"):
                if col_key in props and props[col_key] != "inherit":
                    assert COLOR_RE.match(props[col_key]), f"{pf.name}: invalid color '{props[col_key]}'"
            if "file" in props:
                assert (THEME / props["file"]).is_file(), f"{pf.name}: missing file {props['file']}"
            for slice_key in (
                "menu_pixmap_style",
                "item_pixmap_style",
                "selected_item_pixmap_style",
                "scrollbar_frame",
                "scrollbar_thumb",
                "bar_style",
                "highlight_style",
            ):
                if slice_key in props:
                    check_9slice(props[slice_key])
        assert has_boot_menu, f"{pf.name}: missing + boot_menu!"
        assert "progress_bar" in timeout_ids, f"{pf.name}: missing __timeout__ progress_bar!"
        assert "label" in timeout_ids, f"{pf.name}: missing __timeout__ label!"

    symlinks = [p for p in THEME.rglob("*") if p.is_symlink()]
    assert not symlinks, f"Symlinks found inside theme/: {symlinks}"

    required_icons = [
        "arch",
        "manjaro",
        "debian",
        "ubuntu",
        "linuxmint",
        "fedora",
        "opensuse",
        "linux",
        "gnu-linux",
        "windows",
        "efi",
        "uefi",
        "recovery",
        "memtest",
        "unknown",
    ]
    for icon in required_icons:
        assert (THEME / "icons" / f"{icon}.png").is_file(), f"Missing icon: {icon}.png"

    print(f"[ OK ] Verified {len(preset_files)} theme presets, PFF2 fonts, 9-slice boxes, RGB fallback, and icons.")


def validate_bash_syntax() -> None:
    print("[TEST] Checking Bash syntax on all shell scripts...")
    scripts = sorted(SCRIPTS.rglob("*.sh"))
    assert scripts, "No shell scripts found!"
    for sc in scripts:
        res = subprocess.run(["bash", "-n", str(sc)], capture_output=True, text=True)
        assert res.returncode == 0, f"Syntax error in {sc}:\n{res.stderr}"
    print(f"[ OK ] All {len(scripts)} shell scripts passed bash -n.")


def make_mock_mkconfig(bin_path: Path, cfg_path: Path) -> None:
    """Create a realistic mock grub-mkconfig simulating /etc/grub.d/00_header."""
    bin_path.write_text(
        f"""#!/usr/bin/env bash
set -euo pipefail
out="{cfg_path}"
while [[ $# -gt 0 ]]; do
    case "$1" in
        -o) out="$2"; shift 2 ;;
        *) shift ;;
    esac
done
def_file="${{KIMI_ROOT_PREFIX}}/etc/default/grub"
theme_line="$(grep -E '^GRUB_THEME=' "$def_file" | tail -n 1 | cut -d= -f2- | tr -d '"' || true)"
{{
    echo "# Mock generated grub.cfg"
    if [[ -n "$theme_line" ]]; then
        tdir="${{KIMI_ROOT_PREFIX}}$(dirname "$theme_line")"
        echo "insmod gfxmenu"
        for f in "$tdir"/*.pf2; do
            [[ -f "$f" ]] && echo "loadfont (\\$root)${{f#${{KIMI_ROOT_PREFIX}}}}"
        done
        if compgen -G "$tdir/*.png" >/dev/null; then
            echo "insmod png"
        fi
        echo "set theme=(\\$root)${{theme_line}}"
    fi
    echo "menuentry 'Existing Linux OS' {{ linux /vmlinuz }}"
    echo "menuentry 'Windows Boot Manager' {{ chainloader +1 }}"
}} > "$out"
""",
        encoding="utf-8",
    )
    os.chmod(bin_path, 0o755)


def test_mock_lifecycle(distro_id: str, grub_subdir: str, use_efi_stub: bool = False) -> None:
    label = f"{distro_id} ({grub_subdir}{', EFI stub' if use_efi_stub else ''})"
    print(f"[TEST] Running end-to-end mock-root lifecycle test: {label}...")

    with tempfile.TemporaryDirectory(prefix="kimi-grub-test-") as td:
        root = Path(td)
        (root / "etc").mkdir(parents=True)
        (root / "sys" / "firmware" / "efi").mkdir(parents=True)
        grub_dir = root / grub_subdir.lstrip("/")
        (grub_dir / "x86_64-efi").mkdir(parents=True)
        for mod in ("gfxmenu", "gfxterm", "png", "font"):
            (grub_dir / "x86_64-efi" / f"{mod}.mod").write_bytes(b"")

        # Existing previous theme to verify surgical restoration
        prev_theme_file = grub_dir / "themes" / "previous-theme" / "theme.txt"
        prev_theme_file.parent.mkdir(parents=True)
        prev_theme_file.write_text("# old theme\n", encoding="utf-8")
        prev_theme_str = f"/{grub_subdir.strip('/')}/themes/previous-theme/theme.txt"

        # Existing distro os-release
        (root / "etc" / "os-release").write_text(
            f'ID={distro_id}\nPRETTY_NAME="{distro_id.title()} Test Linux"\n',
            encoding="utf-8",
        )

        # Existing /etc/default/grub with unrelated settings
        default_grub = root / "etc" / "default" / "grub"
        default_grub.parent.mkdir(parents=True, exist_ok=True)
        default_grub.write_text(
            f'GRUB_DEFAULT=0\n'
            f'GRUB_TIMEOUT=7\n'
            f'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash nvidia-drm.modeset=1"\n'
            f'GRUB_THEME="{prev_theme_str}"\n',
            encoding="utf-8",
        )

        # Existing grub.cfg
        grub_cfg = grub_dir / "grub.cfg"
        grub_cfg.write_text("menuentry 'Existing Linux OS' { linux /vmlinuz }\n", encoding="utf-8")

        # Optional Fedora-style EFI stub wrapper (must NOT be overwritten!)
        stub_cfg = None
        if use_efi_stub:
            stub_cfg = root / "boot" / "efi" / "EFI" / distro_id / "grub.cfg"
            stub_cfg.parent.mkdir(parents=True)
            stub_content = "search --no-floppy --fs-uuid 1234\nconfigfile $prefix/grub.cfg\n"
            stub_cfg.write_text(stub_content, encoding="utf-8")

        mock_mk = root / "mock-mkconfig"
        make_mock_mkconfig(mock_mk, grub_cfg)

        empty_lib = root / "empty-library"
        empty_lib.mkdir()
        env = os.environ.copy()
        env["KIMI_ROOT_PREFIX"] = str(root)
        env["KIMI_MOCK_MKCONFIG"] = str(mock_mk)
        env["KIMI_LIBRARY_DIR"] = str(empty_lib)
        env["KIMI_GENERATED_DIR"] = str(root / "generated")
        env["NO_COLOR"] = "1"

        def run_sh(script: str, *args: str, check: bool = True) -> subprocess.CompletedProcess:
            res = subprocess.run(
                ["bash", str(SCRIPTS / script), *args],
                env=env,
                capture_output=True,
                text=True,
            )
            if check and res.returncode != 0:
                raise AssertionError(
                    f"{script} {' '.join(args)} failed ({res.returncode}):\n"
                    f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
                )
            return res

        # 1. Preflight check
        res = run_sh("check-system.sh")
        assert str(grub_cfg) in res.stdout

        # 2. Dry-run must make zero changes
        run_sh("install.sh", "--dry-run", "--background", "fallback")
        assert not (grub_dir / "themes" / "kimi-no-na-wa").exists()
        assert prev_theme_str in default_grub.read_text()

        # 3. Real install (into mock root) using explicit fallback scene
        run_sh("install.sh", "--yes", "--scene", "fallback", "--resolution", "1280x720")
        installed_dir = grub_dir / "themes" / "kimi-no-na-wa"
        assert (installed_dir / "theme.txt").is_file()
        assert (installed_dir / "background.png").is_file()
        assert (installed_dir / "noto-sans-regular-19.pf2").is_file()
        assert "insmod gfxmenu" in grub_cfg.read_text()
        assert "insmod png" in grub_cfg.read_text()
        assert "loadfont" in grub_cfg.read_text()
        assert "kimi-no-na-wa/theme.txt" in grub_cfg.read_text()
        assert "Existing Linux OS" in grub_cfg.read_text()
        assert "Windows Boot Manager" in grub_cfg.read_text()
        assert 'nvidia-drm.modeset=1' in default_grub.read_text()
        if stub_cfg is not None:
            assert stub_cfg.read_text() == stub_content, "EFI stub was overwritten!"

        # 4. Idempotent re-install must preserve original pre-install GRUB_THEME
        run_sh("install.sh", "--yes", "--background", "fallback")
        manifest = (root / "var/lib/kimi-no-na-wa-grub/install-manifest.env").read_text()
        assert f'PREVIOUS_GRUB_THEME="{prev_theme_str}"' in manifest

        # 5. Simulate unrelated user edit before uninstall
        default_grub.write_text(
            default_grub.read_text() + '\nGRUB_CUSTOM_USER_VAR="keep_me"\n',
            encoding="utf-8",
        )

        # 6. Uninstall must remove ONLY kimi-no-na-wa, restore previous theme, and keep user var
        run_sh("uninstall.sh", "--yes")
        assert not installed_dir.exists()
        assert prev_theme_file.is_file(), "Previous theme was deleted!"
        after_uninstall = default_grub.read_text()
        assert f'GRUB_THEME="{prev_theme_str}"' in after_uninstall
        assert 'GRUB_CUSTOM_USER_VAR="keep_me"' in after_uninstall
        assert "kimi-no-na-wa/theme.txt" not in grub_cfg.read_text()

        # 7. Backup restore & corrupted checksum refusal
        b_out = run_sh("backup.sh", "--reason", "test-snap").stdout.strip().splitlines()[-1]
        b_dir = Path(b_out)
        assert (b_dir / "SHA256SUMS").is_file()
        run_sh("restore.sh", "--id", b_dir.name, "--yes")

        # Tamper with backup and verify restore refuses it
        (b_dir / "default-grub").write_text("CORRUPTED\n", encoding="utf-8")
        bad = run_sh("restore.sh", "--id", b_dir.name, "--yes", check=False)
        assert bad.returncode != 0, "restore.sh must refuse corrupted backup!"

    print(f"[ OK ] Mock lifecycle passed: {label}")


def validate_preview_set() -> None:
    print("[TEST] Verifying photo-based publication preview set...")
    required = (
        "preview.png",
        "preview-1280x720.png",
        "preview-long-names.png",
        "preview-tokyo.png",
        "preview-sky.png",
        "preview-fallback.png",
        "real-grub-qemu.png",
    )
    for name in required:
        path = ROOT / "previews" / name
        assert path.is_file() and path.stat().st_size > 0, f"Missing public preview: {name}"
    print("[ OK ] Required public preview set and real-GRUB capture exist.")


def validate_executable_permissions() -> None:
    print("[TEST] Verifying script executable permissions...")
    for path in sorted(SCRIPTS.rglob("*.sh")):
        assert os.access(path, os.X_OK), f"Shell script is not executable: {path}"
    for path in (SCRIPTS / "install.sh", SCRIPTS / "uninstall.sh", SCRIPTS / "backup.sh", SCRIPTS / "restore.sh"):
        assert os.access(path, os.X_OK), f"Required script is not executable: {path}"
    print("[ OK ] Shell script executable permissions verified.")


def test_pillow_backend() -> None:
    print("[TEST] Verifying Pillow backend conversion...")
    try:
        from PIL import Image
    except ImportError:
        raise AssertionError("Pillow is required in the validation environment")

    sys.path.insert(0, str(SCRIPTS / "lib"))
    import image_library

    with tempfile.TemporaryDirectory(prefix="kimi-pillow-test-") as td:
        folder = Path(td)
        src = folder / "Pillow Special Image.JPG"
        dest = folder / "processed.png"
        with Image.new("RGB", (640, 360), (18, 42, 91)) as im:
            im.save(src, format="JPEG")

        original = image_library.magick_bin
        try:
            image_library.magick_bin = lambda: None
            process = image_library.process_image(src, dest, 1280, 720, "center", "none")
        finally:
            image_library.magick_bin = original

        assert process == dest
        assert dest.is_file()
        assert dest.read_bytes()[25] == 2
        with Image.open(dest) as im:
            assert im.size == (1280, 720)
            assert im.mode == "RGB"
    print("[ OK ] Pillow backend conversion passed.")


def git_ignored(relpath: str) -> bool:
    chk = subprocess.run(["git", "check-ignore", "-q", relpath], cwd=str(ROOT))
    return chk.returncode == 0


def test_image_library_workflow() -> None:
    print("[TEST] Verifying bundled image discovery, conversion, gitignore, and selection...")
    for sample in (
        "theme/.generated/install-background-1920x1080.png",
        "local-assets/tokyo/shinjuku.png",
        "previews/local/tokyo-1920x1080.png",
        "theme/elements/Themes/user-added-still.jpg",
    ):
        assert git_ignored(sample), f"CRITICAL: '{sample}' is NOT ignored by .gitignore!"

    bundled_images = sorted((THEME / "elements" / "Themes").glob("*.jpg"))
    assert bundled_images, "No authorized bundled photographs are available."
    assert not git_ignored(str(bundled_images[0].relative_to(ROOT))), (
        "Bundled photographs must be included in the production project."
    )

    keep = subprocess.run(
        ["git", "check-ignore", "-q", "theme/elements/Themes/.gitkeep"],
        cwd=str(ROOT),
    )
    assert keep.returncode != 0, "theme/elements/Themes/.gitkeep must remain tracked"

    help_res = subprocess.run(
        [sys.executable, str(SCRIPTS / "process-background.py"), "--help"],
        capture_output=True,
        text=True,
    )
    assert help_res.returncode == 0, help_res.stderr
    adv = subprocess.run(
        [sys.executable, str(SCRIPTS / "import-scene.py"), "--help"],
        capture_output=True,
        text=True,
    )
    assert adv.returncode == 0, adv.stderr

    with tempfile.TemporaryDirectory(prefix="kimi-library-test-") as td:
        lib = Path(td) / "Themes"
        gen = Path(td) / "generated"
        lib.mkdir()
        gen.mkdir()
        originals: list[Path] = []
        colors = ("#1a2744", "#c4788c", "#f2c078", "#6ea8d9", "#2b1d4a")
        names = (
            "tokyo-01.JPG",
            "sky 02.jpg",
            "comet-01.png",
            "favorite-scene.webp",
            "dusk-horizon.jpeg",
        )
        for name, color in zip(names, colors):
            dest = lib / name
            if name.endswith(".png"):
                subprocess.run(["magick", "-size", "1600x900", f"xc:{color}", str(dest)], check=True)
            else:
                fmt = "jpeg" if name.lower().endswith((".jpg", ".jpeg")) else "webp"
                subprocess.run(
                    ["magick", "-size", "1600x900", f"xc:{color}", f"{fmt}:{dest}"],
                    check=True,
                )
            originals.append(dest)
            original_bytes = dest.read_bytes()

        (lib / ".hidden.jpg").write_bytes(b"hidden")
        (lib / "notes.txt").write_text("unsupported", encoding="utf-8")
        (lib / "invalid.png").write_bytes(b"not a png")

        env = os.environ.copy()
        env["KIMI_LIBRARY_DIR"] = str(lib)
        env["KIMI_GENERATED_DIR"] = str(gen)
        env["NO_COLOR"] = "1"

        listed = subprocess.run(
            [sys.executable, str(SCRIPTS / "process-background.py"), "--list-json", "--library", str(lib)],
            capture_output=True,
            text=True,
            env=env,
        )
        assert listed.returncode == 0, listed.stderr
        records = json.loads(listed.stdout)
        assert len(records) == 6, f"Expected 5 usable plus 1 unreadable record, got {len(records)}"
        names = {rec["name"] for rec in records}
        assert "sky 02.jpg" in names
        assert "invalid.png" in names
        assert "favorite-scene.webp" in names

        space_src = lib / "sky 02.jpg"
        before = space_src.read_bytes()
        out_png = gen / "sky-02-1920x1080.png"
        conv = subprocess.run(
            [
                sys.executable,
                str(SCRIPTS / "process-background.py"),
                "--process",
                str(space_src),
                "--output",
                str(out_png),
                "--width",
                "1920",
                "--height",
                "1080",
                "--crop",
                "center",
                "--scrim",
                "none",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        assert conv.returncode == 0, f"conversion failed:\n{conv.stdout}\n{conv.stderr}"
        assert out_png.is_file()
        assert out_png.read_bytes()[25] == 2, "Converted PNG must be opaque RGB (color_type=2)"
        assert space_src.read_bytes() == before, "Original image must not be modified"

        preview_dir = Path(td) / "personal-previews"
        preview_dir.mkdir(parents=True, exist_ok=True)
        local_preview = subprocess.run(
            [sys.executable, str(SCRIPTS / "render-preview.py"), "--local", "--library", str(lib), "--image", "2", "--output-dir", str(preview_dir)],
            capture_output=True,
            text=True,
            env=env,
        )
        assert local_preview.returncode == 0, local_preview.stderr
        assert any(preview_dir.glob("1920x1080-*-menu.png")), "Missing 1920x1080 local menu preview"
        assert any(preview_dir.glob("1280x720-*-menu.png")), "Missing 1280x720 local menu preview"

        dry = subprocess.run(
            ["bash", str(SCRIPTS / "install.sh"), "--yes", "--dry-run", "--background", "2"],
            capture_output=True,
            text=True,
            env=env,
        )
        assert dry.returncode == 0, dry.stderr + dry.stdout
        assert "sky 02.jpg" in dry.stdout
        assert "Convert a copy" in dry.stdout

        empty = Path(td) / "empty"
        empty.mkdir()
        env_empty = env.copy()
        env_empty["KIMI_LIBRARY_DIR"] = str(empty)
        dry_fb = subprocess.run(
            ["bash", str(SCRIPTS / "install.sh"), "--yes", "--dry-run", "--background", "fallback"],
            capture_output=True,
            text=True,
            env=env_empty,
        )
        assert dry_fb.returncode == 0, dry_fb.stderr
        assert "fallback" in dry_fb.stdout.lower()

        no_fallback_confirm = subprocess.run(
            ["bash", str(SCRIPTS / "install.sh"), "--yes", "--dry-run"],
            capture_output=True,
            text=True,
            env=env_empty,
        )
        assert no_fallback_confirm.returncode != 0
        assert "Re-run with --background fallback" in no_fallback_confirm.stderr

        for original in originals:
            assert original.is_file(), "Installer/tests must not delete library originals"

    print("[ OK ] Image library discovery, conversion, gitignore, and selection verified.")


def test_library_mock_install() -> None:
    print("[TEST] Mock-root install with five library images and numbered selection...")
    with tempfile.TemporaryDirectory(prefix="kimi-grub-lib-install-") as td:
        root = Path(td)
        lib = root / "library"
        lib.mkdir()
        for i, color in enumerate(("#112233", "#334455", "#c4788c", "#88aacc", "#221100"), start=1):
            subprocess.run(
                ["magick", "-size", "1280x720", f"xc:{color}", f"jpeg:{lib / f'scene-{i}.jpg'}"],
                check=True,
            )
        original = (lib / "scene-3.jpg").read_bytes()

        (root / "etc").mkdir()
        (root / "sys" / "firmware" / "efi").mkdir(parents=True)
        grub_dir = root / "boot" / "grub"
        (grub_dir / "x86_64-efi").mkdir(parents=True)
        for mod in ("gfxmenu", "gfxterm", "png", "font"):
            (grub_dir / "x86_64-efi" / f"{mod}.mod").write_bytes(b"")
        (root / "etc" / "os-release").write_text('ID=arch\nPRETTY_NAME="Arch Test"\n', encoding="utf-8")
        default_grub = root / "etc" / "default" / "grub"
        default_grub.parent.mkdir(parents=True)
        default_grub.write_text("GRUB_DEFAULT=0\nGRUB_TIMEOUT=5\n", encoding="utf-8")
        grub_cfg = grub_dir / "grub.cfg"
        grub_cfg.write_text("menuentry 'Linux' { linux /vmlinuz }\n", encoding="utf-8")
        mock_mk = root / "mock-mkconfig"
        make_mock_mkconfig(mock_mk, grub_cfg)

        env = os.environ.copy()
        env["KIMI_ROOT_PREFIX"] = str(root)
        env["KIMI_MOCK_MKCONFIG"] = str(mock_mk)
        env["KIMI_LIBRARY_DIR"] = str(lib)
        env["KIMI_GENERATED_DIR"] = str(root / "generated")
        env["NO_COLOR"] = "1"

        res = subprocess.run(
            ["bash", str(SCRIPTS / "install.sh"), "--yes", "--background", "3", "--resolution", "1280x720"],
            env=env,
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, f"install failed:\n{res.stdout}\n{res.stderr}"
        installed = grub_dir / "themes" / "kimi-no-na-wa"
        assert (installed / "background.png").is_file()
        assert (installed / "background.png").read_bytes()[25] == 2
        assert not (installed / "elements" / "Themes").exists(), "Original library must not be copied into GRUB"
        assert (lib / "scene-3.jpg").read_bytes() == original
        assert "scene-3.jpg" in res.stdout
        manifest = (root / "var/lib/kimi-no-na-wa-grub/install-manifest.env").read_text()
        assert "scene-3.jpg" in manifest
    print("[ OK ] Mock-root library selection and conversion install passed.")


def main() -> int:
    try:
        validate_theme_and_assets()
        validate_bash_syntax()
        validate_preview_set()
        validate_executable_permissions()
        test_pillow_backend()
        test_image_library_workflow()
        test_library_mock_install()
        test_mock_lifecycle("arch", "/boot/grub", use_efi_stub=False)
        test_mock_lifecycle("ubuntu", "/boot/grub", use_efi_stub=False)
        test_mock_lifecycle("fedora", "/boot/grub2", use_efi_stub=True)
        print("\nALL VALIDATION CHECKS PASSED.")
        return 0
    except AssertionError as exc:
        print(f"\n[FAIL] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
