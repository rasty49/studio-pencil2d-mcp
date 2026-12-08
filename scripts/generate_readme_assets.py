"""
Generate genuine Skia-rendered showcase assets in docs/assets/ for the README.
Uses the repository's own AnimeCharacterRig and StylePacks plus Pillow for crisp typography.
"""

import io
import os
import sys
from typing import Dict, List, Tuple

from PIL import Image, ImageDraw, ImageFont
import skia

# Ensure repo src/ is importable when executed directly
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from studio_pencil2d_mcp.engine.skia_canvas import make_surface, surface_to_png_bytes  # noqa: E402
from studio_pencil2d_mcp.rigs.anime_character import AnimeCharacterRig  # noqa: E402
from studio_pencil2d_mcp.styles import get_style  # noqa: E402

ASSETS_DIR = os.path.join(REPO_ROOT, "docs", "assets")
BENCH_CHECK_PNG = os.path.join(REPO_ROOT, "benchmarks", "bench_shot3_check.png")

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_SEMI = r"C:\Windows\Fonts\seguisb.ttf"
FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_MONO = r"C:\Windows\Fonts\consolab.ttf"


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def _skia_to_pil(surf: skia.Surface) -> Image.Image:
    return Image.open(io.BytesIO(surface_to_png_bytes(surf))).convert("RGBA")


def _render_scene_panel(
    style_name: str,
    w: int,
    h: int,
    head_center: Tuple[float, float],
    head_r: float,
    yaw: float = 0.16,
    tilt_deg: float = 0.0,
    expression: str = "gentle_smile",
    gaze: Tuple[float, float] = (0.0, 0.0),
    wind_phase: float = 0.8,
    wind_strength: float = 0.55,
    zoom: float = 1.45,
    pan_y: float = 0.04,
    blur_sigma: float = 11.0,
    include_body: bool = True,
    body_mode: str = "bust",
    shafts: float = 0.62,
) -> Image.Image:
    style = get_style(style_name)
    rig = AnimeCharacterRig(style)
    surf = make_surface(w, h)
    c = surf.getCanvas()

    bg = style.render_background(
        w, h, sun_amount=1.0, zoom=zoom, pan_y=pan_y, blur_sigma=blur_sigma, include_ground=False
    )
    c.drawImage(bg.makeImageSnapshot(), 0, 0)

    layers = rig.render_layers(
        size=(w, h),
        head_center=head_center,
        head_r=head_r,
        yaw=yaw,
        tilt_deg=tilt_deg,
        expression=expression,
        gaze=gaze,
        wind_phase=wind_phase,
        wind_strength=wind_strength,
        sun_amount=1.0,
        include_body=include_body,
        body_mode=body_mode,
    )
    for k in ("body", "face", "hair", "light_effects"):
        c.drawImage(layers[k].makeImageSnapshot(), 0, 0)

    if shafts > 0:
        light = style.render_light_effects(w, h, sun_amount=1.0, shafts=shafts, motes_phase=0.35)
        c.drawImage(light.makeImageSnapshot(), 0, 0)

    return _skia_to_pil(surf)


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg_color: Tuple[int, int, int, int],
    fg_color: Tuple[int, int, int, int],
    pad_x: int = 20,
    pad_y: int = 10,
    outline: Tuple[int, int, int, int] | None = None,
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw, ph = tw + pad_x * 2, th + pad_y * 2 + 4
    draw.rounded_rectangle(
        [x, y, x + pw, y + ph],
        radius=ph // 2,
        fill=bg_color,
        outline=outline,
        width=2 if outline else 0,
    )
    tx = x + (pw - tw) // 2 - bbox[0]
    ty = y + (ph - th) // 2 - bbox[1]
    draw.text((tx, ty), text, font=font, fill=fg_color)
    return x + pw


def _draw_logo_mark(canvas: Image.Image, x: int, y: int, size: int = 64) -> None:
    """Render crisp logo badge using Skia supersampling so edges are razor-sharp."""
    scale = 2
    s = size * scale
    surf = make_surface(s, s)
    c = surf.getCanvas()

    # Rounded dark badge + amber border
    rr = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(4, 4, s - 8, s - 8), 28, 28)
    c.drawRRect(rr, skia.Paint(Color=skia.Color(30, 41, 59, 255), AntiAlias=True))
    c.drawRRect(rr, skia.Paint(Color=skia.Color(245, 158, 11, 230), Style=skia.Paint.kStroke_Style, StrokeWidth=4, AntiAlias=True))

    # Inner subtle film frame
    ir = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(18, 18, s - 36, s - 36), 14, 14)
    c.drawRRect(ir, skia.Paint(Color=skia.Color(245, 158, 11, 130), Style=skia.Paint.kStroke_Style, StrokeWidth=2.5, AntiAlias=True))

    # Diagonal pencil
    c.save()
    c.translate(s * 0.5, s * 0.5)
    c.rotate(-45)
    c.drawRect(skia.Rect.MakeXYWH(-20, -11, 36, 22), skia.Paint(Color=skia.Color(245, 158, 11, 255), AntiAlias=True))
    c.drawRect(skia.Rect.MakeXYWH(-20, -11, 36, 7), skia.Paint(Color=skia.Color(251, 191, 36, 255), AntiAlias=True))
    c.drawRect(skia.Rect.MakeXYWH(16, -11, 8, 22), skia.Paint(Color=skia.Color(203, 213, 225, 255), AntiAlias=True))
    c.drawRoundRect(skia.Rect.MakeXYWH(24, -11, 10, 22), 4, 4, skia.Paint(Color=skia.Color(244, 63, 94, 255), AntiAlias=True))

    cone = skia.Path()
    cone.moveTo(-20, -11)
    cone.lineTo(-40, 0)
    cone.lineTo(-20, 11)
    cone.close()
    c.drawPath(cone, skia.Paint(Color=skia.Color(253, 230, 138, 255), AntiAlias=True))

    tip = skia.Path()
    tip.moveTo(-32, -4.4)
    tip.lineTo(-42, 0)
    tip.lineTo(-32, 4.4)
    tip.close()
    c.drawPath(tip, skia.Paint(Color=skia.Color(255, 251, 235, 255), AntiAlias=True))
    c.restore()

    # 4-point sparkle top right
    sp = skia.Path()
    cx, cy, r_out, r_in = s * 0.72, s * 0.28, 13.0, 3.6
    sp.moveTo(cx, cy - r_out)
    sp.lineTo(cx + r_in, cy - r_in)
    sp.lineTo(cx + r_out, cy)
    sp.lineTo(cx + r_in, cy + r_in)
    sp.lineTo(cx, cy + r_out)
    sp.lineTo(cx - r_in, cy + r_in)
    sp.lineTo(cx - r_out, cy)
    sp.lineTo(cx - r_in, cy - r_in)
    sp.close()
    c.drawPath(sp, skia.Paint(Color=skia.Color(253, 230, 138, 255), AntiAlias=True))

    badge = _skia_to_pil(surf).resize((size, size), Image.Resampling.LANCZOS)
    canvas.alpha_composite(badge, (x, y))


def generate_cover_banner() -> str:
    w, h = 1600, 520
    # Subtle smooth horizontal studio sheen on left panel (opaque RGB/alpha=255)
    base = Image.new("RGBA", (w, h), (15, 23, 42, 255))

    # Render live Skia Ghibli morning bust on right side (880x520)
    rw = 880
    art = _render_scene_panel(
        style_name="ghibli_morning",
        w=rw,
        h=h,
        head_center=(545.0, 292.0),
        head_r=172.0,
        yaw=-0.16,
        tilt_deg=-2.0,
        expression="gentle_smile",
        gaze=(-0.06, -0.02),
        wind_phase=0.9,
        wind_strength=0.60,
        zoom=1.45,
        pan_y=0.04,
        blur_sigma=10.0,
        include_body=True,
        body_mode="bust",
        shafts=0.68,
    )

    # Smooth horizontal fade mask across left 320px of artwork
    mask = Image.new("L", (rw, h), 255)
    fade_w = 320
    row_vals = []
    for x in range(rw):
        if x < fade_w:
            t = x / float(fade_w)
            t = t * t * (3.0 - 2.0 * t)
            row_vals.append(int(round(255 * t)))
        else:
            row_vals.append(255)
    mask.putdata(row_vals * h)
    art.putalpha(mask)
    base.alpha_composite(art, (w - rw, 0))

    draw = ImageDraw.Draw(base)

    # Logo + Title
    _draw_logo_mark(base, 72, 74, size=66)
    draw.text((156, 75), "studio-pencil2d-mcp", font=_font(FONT_BOLD, 50), fill=(248, 250, 252, 255))

    # Subtitle & Tagline
    draw.text(
        (74, 174),
        "Skia-Powered Stylized 2D Animation MCP Server",
        font=_font(FONT_SEMI, 26),
        fill=(226, 232, 240, 255),
    )
    draw.text(
        (74, 212),
        "for Pencil2D with Pluggable Daily Style Packs",
        font=_font(FONT_SEMI, 26),
        fill=(226, 232, 240, 255),
    )
    draw.text(
        (74, 268),
        "Canonical Bezier rigs  ·  Real camera pan & zoom  ·  Raw-pipe FFmpeg export",
        font=_font(FONT_REG, 19),
        fill=(148, 163, 184, 255),
    )

    # Metric pill badges
    px = 74
    px = _draw_pill(draw, px, 344, "9.6x Faster", _font(FONT_BOLD, 18), (245, 158, 11, 255), (15, 23, 42, 255)) + 16
    px = _draw_pill(draw, px, 344, "1080p @ 24 fps", _font(FONT_BOLD, 18), (20, 184, 166, 255), (15, 23, 42, 255)) + 16
    _draw_pill(draw, px, 344, "12 MCP Tools", _font(FONT_BOLD, 18), (99, 102, 241, 255), (255, 255, 255, 255))

    # Subtle bottom-right attribution caption
    cap = "Rendered live with ghibli_morning + AnimeCharacterRig"
    cb = draw.textbbox((0, 0), cap, font=_font(FONT_REG, 13))
    draw.rounded_rectangle([w - (cb[2] - cb[0]) - 46, h - 38, w - 18, h - 14], radius=12, fill=(15, 23, 42, 180))
    draw.text((w - (cb[2] - cb[0]) - 32, h - 35), cap, font=_font(FONT_REG, 13), fill=(226, 232, 240, 230))

    out = os.path.join(ASSETS_DIR, "cover-banner.png")
    base.save(out, "PNG")
    return out


def generate_benchmark_chart() -> str:
    w, h = 1400, 720
    img = Image.new("RGBA", (w, h), (11, 17, 32, 255))
    draw = ImageDraw.Draw(img)

    # Outer dark slate card
    draw.rounded_rectangle([26, 22, w - 26, h - 22], radius=24, fill=(15, 23, 42, 255), outline=(30, 41, 59, 255), width=2)

    # Header
    draw.text((68, 50), "Measured Performance: Skia Engine vs. Pillow Baseline", font=_font(FONT_BOLD, 30), fill=(248, 250, 252, 255))
    draw.text(
        (68, 96),
        "Shot 3  ·  1920x1080 @ 24 fps  ·  288 frames (12s)  ·  120 keyframes  ·  5 layers  ·  6 CPU workers",
        font=_font(FONT_REG, 18),
        fill=(148, 163, 184, 255),
    )

    # Legend top-right
    lx = 980
    draw.rounded_rectangle([lx, 56, lx + 18, 74], radius=4, fill=(100, 116, 139, 255))
    draw.text((lx + 28, 53), "Baseline: Pillow + pencil2d-mcp", font=_font(FONT_REG, 16), fill=(203, 213, 225, 255))
    draw.rounded_rectangle([lx, 88, lx + 18, 106], radius=4, fill=(245, 158, 11, 255))
    draw.text((lx + 28, 85), "studio-pencil2d-mcp (Skia C++)", font=_font(FONT_SEMI, 16), fill=(253, 230, 138, 255))

    draw.line([(68, 140), (w - 68, 140)], fill=(30, 41, 59, 255), width=2)

    rows = [
        ("Render 120 Keyframes", "5 layers @ 1080p, 6 workers", 418.7, 22.39, "s", "18.7x faster"),
        ("Export 288 Frames", "H.264 MP4, 168 held cached", 421.4, 64.97, "s", "6.5x faster"),
        ("Total End-to-End", "Render + Save .pclx + Export", 840.1, 87.48, "s", "9.6x faster"),
        (".pclx Archive Size", "ZIP_STORED + SHA-256 dedup", 82.7, 30.17, "MB", "2.7x smaller"),
    ]

    bar_x = 408
    max_bar_w = 590
    y0 = 172
    row_h = 116

    f_lbl = _font(FONT_SEMI, 21)
    f_sub = _font(FONT_REG, 15)
    f_val_b = _font(FONT_MONO, 17)
    f_val_s = _font(FONT_MONO, 18)
    f_badge = _font(FONT_BOLD, 17)

    for idx, (title, sub, base_v, skia_v, unit, speedup) in enumerate(rows):
        ry = y0 + idx * row_h

        # Alternating subtle opaque row strip (alpha=255 so page background never bleeds through)
        if idx % 2 == 0:
            draw.rounded_rectangle([54, ry - 8, w - 54, ry + 94], radius=14, fill=(22, 33, 56, 255))

        draw.text((74, ry + 12), title, font=f_lbl, fill=(241, 245, 249, 255))
        draw.text((74, ry + 44), sub, font=f_sub, fill=(148, 163, 184, 255))

        # Baseline bar (100% of row scale)
        bw = max_bar_w
        draw.rounded_rectangle([bar_x, ry + 10, bar_x + bw, ry + 38], radius=7, fill=(100, 116, 139, 255))
        draw.text((bar_x + bw + 14, ry + 13), f"{base_v:.1f} {unit}", font=f_val_b, fill=(203, 213, 225, 255))

        # Skia bar
        sw = max(20, int(round(max_bar_w * (skia_v / base_v))))
        draw.rounded_rectangle([bar_x, ry + 48, bar_x + sw, ry + 76], radius=7, fill=(245, 158, 11, 255))
        draw.text((bar_x + sw + 14, ry + 51), f"{skia_v:.2f} {unit}", font=f_val_s, fill=(253, 230, 138, 255))

        # Emerald speedup pill on far right
        _draw_pill(
            draw,
            1165,
            ry + 22,
            speedup,
            f_badge,
            (6, 78, 59, 255),
            (52, 211, 153, 255),
            pad_x=18,
            pad_y=8,
            outline=(16, 185, 129, 255),
        )

    # Footer
    draw.line([(68, h - 78), (w - 68, h - 78)], fill=(30, 41, 59, 255), width=2)
    draw.text(
        (68, h - 58),
        "Reproduce: python benchmarks/bench_shot3.py    ·    .pclx archive save time: 0.12 s",
        font=_font(FONT_MONO, 15),
        fill=(148, 163, 184, 255),
    )

    out = os.path.join(ASSETS_DIR, "benchmark-chart.png")
    img.save(out, "PNG")
    return out


def generate_style_packs() -> str:
    w, h = 1600, 900
    half_w = w // 2
    canvas = Image.new("RGBA", (w, h), (15, 23, 42, 255))

    specs = [
        ("ghibli_morning", "ghibli_morning  ·  Early Morning After Rain", 0),
        ("ghibli_golden", "ghibli_golden  ·  Golden Hour Meadow", half_w),
    ]

    for style_name, label, x_off in specs:
        panel = _render_scene_panel(
            style_name=style_name,
            w=half_w,
            h=h,
            head_center=(half_w * 0.50, h * 0.50),
            head_r=210.0,
            yaw=0.20,
            expression="gentle_smile",
            wind_phase=0.8,
            wind_strength=0.55,
            zoom=1.38,
            pan_y=0.02,
            blur_sigma=11.0,
            include_body=True,
            body_mode="bust",
            shafts=0.62,
        )
        canvas.alpha_composite(panel, (x_off, 0))

    draw = ImageDraw.Draw(canvas)

    # Center split line
    draw.line([(half_w, 0), (half_w, h)], fill=(15, 23, 42, 255), width=4)

    for style_name, label, x_off in specs:
        sp = get_style(style_name)

        # Top pill header
        _draw_pill(
            draw,
            x_off + 24,
            22,
            label,
            _font(FONT_SEMI, 20),
            (15, 23, 42, 220),
            (248, 250, 252, 255),
            pad_x=22,
            pad_y=10,
            outline=(148, 163, 184, 120),
        )

        # Bottom translucent swatch bar
        bar_y = h - 86
        draw.rectangle([x_off + (2 if x_off else 0), bar_y, x_off + half_w - (0 if x_off else 2), h], fill=(15, 23, 42, 226))
        swatches: List[Tuple[str, Tuple[int, int, int]]] = [
            ("Sky", sp.sky_mid),
            ("Skin", sp.skin_base),
            ("Shadow", sp.skin_shadow),
            ("Hair", sp.hair_base),
            ("Outfit", sp.coat_base),
            ("Sun Rim", sp.skin_rim),
        ]
        slot_w = (half_w - 48) // len(swatches)
        for i, (sname, rgb) in enumerate(swatches):
            sx = x_off + 24 + i * slot_w
            sy = bar_y + 18
            draw.rounded_rectangle([sx, sy, sx + 34, sy + 34], radius=8, fill=(rgb[0], rgb[1], rgb[2], 255), outline=(248, 250, 252, 160), width=1)
            draw.text((sx + 42, sy + 7), sname, font=_font(FONT_SEMI, 15), fill=(226, 232, 240, 255))

    out = os.path.join(ASSETS_DIR, "style-packs.png")
    canvas.save(out, "PNG")
    return out


def generate_character_sheet() -> str:
    w, h = 1600, 900
    sheet = Image.new("RGBA", (w, h), (246, 243, 236, 255))
    draw = ImageDraw.Draw(sheet)

    draw.text((58, 30), "Canonical Bezier Character Rig  —  studio-pencil2d-mcp", font=_font(FONT_BOLD, 30), fill=(59, 36, 26, 255))
    draw.text(
        (58, 72),
        "Consistent eye & face geometry, two-tone cel shading, and warm rim light across angles and expressions",
        font=_font(FONT_REG, 18),
        fill=(120, 94, 80, 255),
    )

    cards = [
        ("Front View", "ghibli_morning", 0.00, "calm", (0.0, 0.0), 96.0, 0.56),
        ("3/4 View", "ghibli_morning", 0.38, "calm", (0.08, -0.02), 96.0, 0.56),
        ("Calm (Close-Up)", "ghibli_morning", 0.14, "calm", (0.10, -0.08), 124.0, 0.58),
        ("Surprised", "ghibli_morning", 0.12, "surprised", (0.0, -0.04), 120.0, 0.58),
        ("Laughing", "ghibli_morning", 0.14, "laughing", (0.04, 0.0), 120.0, 0.58),
        ("Golden Hour Lighting", "ghibli_golden", -0.20, "gentle_smile", (-0.06, 0.0), 112.0, 0.56),
    ]

    cols, rows = 3, 2
    margin_x = 58
    gap_x = 26
    gap_y = 26
    top_y = 120
    card_w = (w - margin_x * 2 - gap_x * (cols - 1)) // cols  # 477
    card_h = (h - top_y - 38 - gap_y * (rows - 1)) // rows    # 358
    footer_h = 48
    art_h = card_h - footer_h

    f_card = _font(FONT_SEMI, 19)
    f_tag = _font(FONT_MONO, 13)

    for idx, (title, style_name, yaw, expr, gaze, hr, hc_y_ratio) in enumerate(cards):
        col = idx % cols
        row = idx // cols
        cx = margin_x + col * (card_w + gap_x)
        cy = top_y + row * (card_h + gap_y)

        # Render art panel matching exact card art box
        art = _render_scene_panel(
            style_name=style_name,
            w=card_w,
            h=art_h,
            head_center=(card_w * 0.50, art_h * hc_y_ratio),
            head_r=hr,
            yaw=yaw,
            expression=expr,
            gaze=gaze,
            wind_phase=0.6 + idx * 0.4,
            wind_strength=0.45,
            zoom=1.40,
            blur_sigma=10.0,
            include_body=True,
            body_mode="bust",
            shafts=0.45,
        )

        # Card composite with rounded corners
        card_img = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
        card_img.paste(art, (0, 0))
        cmask = Image.new("L", (card_w, card_h), 0)
        ImageDraw.Draw(cmask).rounded_rectangle([0, 0, card_w, card_h], radius=16, fill=255)
        sheet.paste(card_img, (cx, cy), cmask)

        # Card footer divider & border
        draw.line([(cx, cy + art_h), (cx + card_w, cy + art_h)], fill=(224, 214, 202, 255), width=1)
        draw.rounded_rectangle([cx, cy, cx + card_w, cy + card_h], radius=16, outline=(212, 200, 186, 255), width=2)

        draw.text((cx + 18, cy + art_h + 12), title, font=f_card, fill=(59, 36, 26, 255))
        tag_bbox = draw.textbbox((0, 0), style_name, font=f_tag)
        draw.text(
            (cx + card_w - (tag_bbox[2] - tag_bbox[0]) - 18, cy + art_h + 16),
            style_name,
            font=f_tag,
            fill=(140, 111, 93, 255),
        )

    out = os.path.join(ASSETS_DIR, "character-sheet.png")
    sheet.save(out, "PNG")
    return out


def generate_contact_sheet() -> str:
    if not os.path.exists(BENCH_CHECK_PNG):
        raise FileNotFoundError(f"Missing benchmark contact sheet: {BENCH_CHECK_PNG}")
    im = Image.open(BENCH_CHECK_PNG).convert("RGBA")
    target_w = 1600
    target_h = int(round(im.height * (target_w / float(im.width))))
    im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)
    out = os.path.join(ASSETS_DIR, "contact-sheet.png")
    im.save(out, "PNG")
    return out


def main() -> None:
    os.makedirs(ASSETS_DIR, exist_ok=True)
    outputs = [
        generate_cover_banner(),
        generate_benchmark_chart(),
        generate_style_packs(),
        generate_character_sheet(),
        generate_contact_sheet(),
    ]
    for p in outputs:
        print(f"Generated {p} ({os.path.getsize(p) // 1024} KB)")


if __name__ == "__main__":
    main()
