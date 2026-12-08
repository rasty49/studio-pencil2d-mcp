"""
Pluggable Style Pack registry with automatic discovery.
Drop any new `<style_name>.py` file exposing `STYLE = StylePack(...)` into `styles/`
(or a directory pointed to by STUDIO_PENCIL2D_STYLES_DIR) and it is auto-registered.
"""

import importlib
import importlib.util
import math
import os
import pkgutil
import random
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple
import skia

from ..engine.skia_canvas import make_surface, sk_color, stroke_tapered_bezier

RGB = Tuple[int, int, int]


@dataclass
class StylePack:
    name: str
    title: str
    description: str
    sun_side: str = "right"  # "right" or "left"
    guide_notes: List[str] = field(default_factory=list)

    # Ink
    ink_brown: RGB = (66, 41, 31)
    ink_lash: RGB = (46, 26, 20)
    ink_brow: RGB = (84, 50, 34)
    ink_soft: RGB = (122, 84, 66)

    # Skin
    skin_base: RGB = (249, 228, 209)
    skin_shadow: RGB = (224, 219, 216)
    skin_rim: RGB = (255, 246, 214)
    skin_blush: RGB = (238, 144, 132)

    # Eyes
    sclera: RGB = (250, 247, 241)
    sclera_shadow: RGB = (198, 214, 222)
    iris_rim: RGB = (68, 36, 20)
    iris_top: RGB = (88, 48, 25)
    iris_mid: RGB = (138, 79, 36)
    iris_lower: RGB = (206, 136, 54)
    iris_glow: RGB = (240, 180, 86)
    pupil: RGB = (38, 21, 16)
    catchlight_big: RGB = (255, 253, 246)
    catchlight_small: RGB = (255, 245, 224)

    # Mouth
    mouth_inner: RGB = (148, 68, 66)
    tongue: RGB = (224, 128, 122)
    teeth: RGB = (253, 249, 242)

    # Hair
    hair_base: RGB = (86, 52, 37)
    hair_shadow: RGB = (48, 49, 58)
    hair_sheen: RGB = (132, 84, 58)
    hair_rim: RGB = (242, 214, 150)

    # Coat / Outfit
    coat_base: RGB = (217, 167, 56)
    coat_shadow: RGB = (108, 118, 74)
    coat_hood_in: RGB = (84, 96, 60)
    coat_rim: RGB = (249, 228, 148)
    toggle_brown: RGB = (92, 56, 36)
    legging_base: RGB = (98, 92, 98)
    legging_shadow: RGB = (64, 70, 78)
    boots_base: RGB = (58, 84, 88)
    boots_shadow: RGB = (38, 56, 64)
    boots_rim: RGB = (224, 218, 160)

    # Environment
    sky_haze_l: RGB = (164, 198, 198)
    sky_mid: RGB = (212, 228, 218)
    sky_sun_r: RGB = (250, 240, 202)
    cloud_shade: RGB = (198, 220, 218)
    cloud_lit: RGB = (252, 246, 224)
    hill_far: RGB = (142, 178, 174)
    hill_mid: RGB = (102, 146, 138)
    forest_deep: RGB = (46, 86, 80)
    leaf_shadow: RGB = (42, 86, 74)
    leaf_mid: RGB = (76, 128, 84)
    leaf_sun: RGB = (144, 176, 90)
    leaf_rim: RGB = (234, 236, 152)
    grass_dark: RGB = (52, 94, 76)
    grass_mid: RGB = (92, 138, 86)
    grass_lit: RGB = (176, 200, 108)
    mud_moss: RGB = (78, 98, 84)
    drop_fill: RGB = (216, 240, 244)
    drop_spec: RGB = (255, 253, 246)
    drop_rim: RGB = (96, 138, 146)

    def palette_swatches(self) -> Dict[str, RGB]:
        return {
            "Ink": self.ink_brown,
            "Skin Base": self.skin_base,
            "Skin Shadow": self.skin_shadow,
            "Sun Rim": self.skin_rim,
            "Blush": self.skin_blush,
            "Iris Top": self.iris_top,
            "Iris Glow": self.iris_glow,
            "Hair Base": self.hair_base,
            "Hair Shadow": self.hair_shadow,
            "Hair Rim": self.hair_rim,
            "Outfit Base": self.coat_base,
            "Outfit Shadow": self.coat_shadow,
            "Outfit Rim": self.coat_rim,
        }

    def render_background(
        self,
        w: int = 1920,
        h: int = 1080,
        sun_amount: float = 1.0,
        zoom: float = 1.0,
        pan_x: float = 0.0,
        pan_y: float = 0.0,
        blur_sigma: float = 0.0,
        include_ground: bool = True,
    ) -> skia.Surface:
        """Fast native Skia painterly background with optional bokeh blur."""
        surf = make_surface(w, h)
        c = surf.getCanvas()

        # Sky gradient
        sun_x = w * (0.90 if self.sun_side == "right" else 0.12)
        sky_shader = skia.GradientShader.MakeLinear(
            points=[(0.0 if self.sun_side == "right" else float(w), 0.0), (sun_x, h * 0.52)],
            colors=[sk_color(self.sky_haze_l), sk_color(self.sky_mid), sk_color(self.sky_sun_r)],
            positions=[0.0, 0.55, 1.0],
        )
        c.drawRect(skia.Rect.MakeWH(w, h), skia.Paint(Shader=sky_shader))

        def sx(xn: float) -> float:
            return (xn - 0.5) * w * zoom + w * 0.5 + pan_x * w

        def sy(yn: float) -> float:
            return (yn - 0.5) * h * zoom + h * 0.5 + pan_y * h

        c.save()
        if blur_sigma > 0.5:
            layer_paint = skia.Paint(ImageFilter=skia.ImageFilters.Blur(blur_sigma, blur_sigma))
            c.saveLayer(None, layer_paint)

        # Layered clouds
        for cx_n, cy_n, rw_n, rh_n in ((0.18, 0.20, 0.24, 0.055), (0.55, 0.14, 0.30, 0.065), (0.84, 0.24, 0.22, 0.050)):
            cx, cy, rw, rh = cx_n * w, cy_n * h, rw_n * w, rh_n * h
            c.drawOval(skia.Rect.MakeLTRB(cx - rw, cy - rh * 0.3, cx + rw, cy + rh),
                       skia.Paint(Color=sk_color(self.cloud_shade), AntiAlias=True))
            for ox, oy, sx_r, sy_r in ((-0.42, -0.22, 0.52, 0.72), (0.0, -0.35, 0.60, 0.85), (0.45, -0.18, 0.48, 0.68)):
                c.drawOval(
                    skia.Rect.MakeLTRB(cx + ox * rw - sx_r * rw, cy + oy * rh - sy_r * rh,
                                       cx + ox * rw + sx_r * rw, cy + oy * rh + sy_r * rh),
                    skia.Paint(Color=sk_color(self.cloud_lit), AntiAlias=True),
                )

        # Far & mid misty ridges
        for ridge_pts, col in (
            ([(-0.2, 1.1), (-0.2, 0.56), (0.08, 0.48), (0.28, 0.53), (0.52, 0.45), (0.76, 0.51), (1.05, 0.46), (1.2, 0.50), (1.2, 1.1)], self.hill_far),
            ([(-0.2, 1.1), (-0.2, 0.64), (0.05, 0.56), (0.18, 0.60), (0.36, 0.52), (0.54, 0.58), (0.72, 0.53), (0.92, 0.59), (1.2, 0.54), (1.2, 1.1)], self.hill_mid),
        ):
            p = skia.Path()
            p.moveTo(sx(ridge_pts[0][0]), sy(ridge_pts[0][1]))
            for rx, ry in ridge_pts[1:]:
                p.lineTo(sx(rx), sy(ry))
            p.close()
            c.drawPath(p, skia.Paint(Color=sk_color(col), AntiAlias=True))

        # Trees & foliage
        for tx, ty_t, ty_b, tw in ((0.12, 0.18, 0.78, 0.048), (0.24, 0.30, 0.75, 0.032), (0.84, 0.22, 0.76, 0.040)):
            x0, x1 = sx(tx - tw * 0.5), sx(tx + tw * 0.5)
            y0, y1 = sy(ty_t), sy(ty_b)
            c.drawRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), skia.Paint(Color=sk_color(self.forest_deep)))
            rim_w = max(4.0, tw * w * 0.18)
            if self.sun_side == "right":
                c.drawRect(skia.Rect.MakeLTRB(x1 - rim_w, y0, x1, y1), skia.Paint(Color=sk_color(self.leaf_sun)))
            else:
                c.drawRect(skia.Rect.MakeLTRB(x0, y0, x0 + rim_w, y1), skia.Paint(Color=sk_color(self.leaf_sun)))

        for fx, fy, frx, fry, lit in (
            (0.10, 0.30, 0.16, 0.12, True), (0.22, 0.24, 0.14, 0.10, False),
            (0.86, 0.28, 0.18, 0.13, True), (0.96, 0.42, 0.15, 0.12, True),
        ):
            cx, cy = sx(fx), sy(fy)
            rx, ry = frx * w * zoom, fry * h * zoom
            c.drawOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry),
                       skia.Paint(Color=sk_color(self.leaf_shadow), AntiAlias=True))
            if lit:
                c.drawOval(skia.Rect.MakeLTRB(cx - rx * 0.3, cy - ry * 0.85, cx + rx * 0.95, cy + ry * 0.4),
                           skia.Paint(Color=sk_color(self.leaf_mid), AntiAlias=True))
                c.drawOval(skia.Rect.MakeLTRB(cx + rx * 0.1, cy - ry * 0.78, cx + rx * 0.92, cy + ry * 0.05),
                           skia.Paint(Color=sk_color(self.leaf_sun), AntiAlias=True))

        if include_ground:
            gy = sy(0.73)
            g1 = skia.Path()
            for idx_p, (gx, gy_p) in enumerate([(0, gy + 15), (w * 0.28, gy - 12), (w * 0.65, gy - 6), (w, gy + 8), (w, h), (0, h)]):
                g1.moveTo(gx, gy_p) if idx_p == 0 else g1.lineTo(gx, gy_p)
            g1.close()
            c.drawPath(g1, skia.Paint(Color=sk_color(self.grass_dark)))
            c.drawOval(skia.Rect.MakeLTRB(sx(0.50), gy + 20 * zoom, sx(1.04), gy + 180 * zoom),
                       skia.Paint(Color=sk_color(self.grass_lit), AntiAlias=True))

        if blur_sigma > 0.5:
            c.restore()  # end blur layer
            # Soft sunlit bokeh blobs
            rng_b = random.Random(7)
            bp = skia.Paint(
                Color=sk_color(self.sky_sun_r, 32),
                AntiAlias=True,
                MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 20.0),
            )
            for _ in range(12):
                bx = rng_b.uniform(0.45, 0.98) * w
                by = rng_b.uniform(0.10, 0.88) * h
                br = rng_b.uniform(22.0, 52.0)
                c.drawCircle(bx, by, br, bp)

        c.restore()
        return surf

    def render_light_effects(
        self,
        w: int = 1920,
        h: int = 1080,
        sun_amount: float = 1.0,
        shafts: float = 0.6,
        motes_phase: float = 0.0,
    ) -> skia.Surface:
        surf = make_surface(w, h)
        if sun_amount <= 0.02:
            return surf
        c = surf.getCanvas()
        if shafts > 0.02:
            sw, sh = max(120, w // 4), max(68, h // 4)
            shaft_surf = make_surface(sw, sh)
            sc = shaft_surf.getCanvas()
            beam_paint = skia.Paint(
                Color=sk_color(self.sky_sun_r, int(round(30 * sun_amount * shafts))),
                AntiAlias=True,
                MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 7.0),
            )
            for pts in (
                [(sw * 0.72, -5), (sw * 0.92, -5), (sw * 0.45, sh + 5), (sw * 0.25, sh + 5)],
                [(sw * 0.94, -5), (sw + 20, -5), (sw * 0.72, sh + 5), (sw * 0.52, sh + 5)],
            ):
                p = skia.Path()
                p.moveTo(pts[0][0], pts[0][1])
                for px, py in pts[1:]:
                    p.lineTo(px, py)
                p.close()
                sc.drawPath(p, beam_paint)
            c.drawImageRect(
                shaft_surf.makeImageSnapshot(),
                skia.Rect.MakeWH(w, h),
                skia.SamplingOptions(skia.FilterMode.kLinear),
            )

        rng = random.Random(19)
        for i in range(16):
            mx = (rng.uniform(0.20, 0.95) * w + math.sin(motes_phase + i) * 18) % w
            my = (rng.uniform(0.10, 0.88) * h + math.cos(motes_phase * 0.7 + i * 1.3) * 14) % h
            mr = rng.uniform(2.5, 5.5)
            alpha = int(round((110 + 70 * math.sin(motes_phase * 1.4 + i)) * sun_amount))
            c.drawCircle(mx, my, mr, skia.Paint(Color=sk_color(self.drop_spec, max(20, min(210, alpha))), AntiAlias=True))

        return surf


_STYLE_CACHE: Optional[Dict[str, StylePack]] = None


def discover_styles(force_reload: bool = False) -> Dict[str, StylePack]:
    """Auto-discover StylePack modules in built-in styles/ and STUDIO_PENCIL2D_STYLES_DIR."""
    global _STYLE_CACHE
    if _STYLE_CACHE is not None and not force_reload:
        return _STYLE_CACHE

    styles: Dict[str, StylePack] = {}
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    for _, mod_name, is_pkg in pkgutil.iter_modules([pkg_dir]):
        if is_pkg or mod_name.startswith("_"):
            continue
        mod = importlib.import_module(f"{__name__}.{mod_name}")
        sp = getattr(mod, "STYLE", None)
        if isinstance(sp, StylePack):
            styles[sp.name] = sp

    extra_dir = os.environ.get("STUDIO_PENCIL2D_STYLES_DIR")
    if extra_dir and os.path.isdir(extra_dir):
        for fn in sorted(os.listdir(extra_dir)):
            if fn.endswith(".py") and not fn.startswith("_"):
                spec = importlib.util.spec_from_file_location(f"custom_style_{fn[:-3]}", os.path.join(extra_dir, fn))
                if spec and spec.loader:
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    sp = getattr(mod, "STYLE", None)
                    if isinstance(sp, StylePack):
                        styles[sp.name] = sp

    _STYLE_CACHE = styles
    return styles


def list_styles() -> List[Dict[str, str]]:
    return [
        {"name": s.name, "title": s.title, "description": s.description, "sun_side": s.sun_side}
        for s in discover_styles().values()
    ]


def get_style(name: str) -> StylePack:
    styles = discover_styles()
    if name not in styles:
        raise KeyError(f"Unknown style '{name}'. Available: {list(styles.keys())}")
    return styles[name]
