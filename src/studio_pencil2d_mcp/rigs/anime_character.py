"""
Canonical Skia-native Bezier anime character rig (age ~10).
Themed dynamically by any StylePack while keeping facial proportions 100% locked.
Renders directly at 1x resolution with native Skia anti-aliasing in ~5-15 ms/frame.
"""

import math
from typing import Dict, List, Optional, Tuple
import skia

from ..engine.skia_canvas import (
    Pt,
    draw_soft_blush,
    fill_bezier,
    make_surface,
    paint_cel_shape,
    segs_to_path,
    sk_color,
    stroke_tapered_bezier,
)
from ..styles import StylePack

# Locked normalized facial landmarks (in multiples of head_r)
EYE_Y = 0.08
BROW_Y = -0.23
NOSE_Y = 0.37
MOUTH_Y = 0.59
CHEEK_Y = 0.34
CHIN_Y = 0.94


def _scale_pt(p: Pt, cx: float, cy: float, s: float) -> Pt:
    return (cx + p[0] * s, cy + p[1] * s)


def _scale_segs(segs: List[Tuple], cx: float, cy: float, s: float) -> List[Tuple]:
    return [(seg[0], *(_scale_pt(p, cx, cy, s) for p in seg[1:])) for seg in segs]


class AnimeCharacterRig:
    """Skia-powered canonical anime child character rig supporting any StylePack."""

    def __init__(self, style: StylePack):
        self.style = style

    def render_layers_cropped(
        self,
        size: Tuple[int, int],
        head_center: Tuple[float, float],
        head_r: float,
        yaw: float = 0.0,
        tilt_deg: float = 0.0,
        expression: str = "calm",
        blink: float = 0.0,
        gaze: Tuple[float, float] = (0.0, 0.0),
        wind_phase: float = 0.0,
        wind_strength: float = 0.35,
        breath: float = 0.0,
        sun_amount: float = 1.0,
        include_body: bool = True,
        body_mode: str = "bust",
        coat_sway: float = 0.0,
        light_sweep: Optional[float] = None,
    ) -> Dict[str, Tuple[skia.Surface, int, int]]:
        """Render directly on a tight bounding-box Skia surface -> (surface, top_left_x, top_left_y)."""
        w, h = size
        R = float(head_r)
        x0 = max(0, int(math.floor(head_center[0] - R * 2.1)))
        x1 = min(w, int(math.ceil(head_center[0] + R * 2.1)))
        y0 = max(0, int(math.floor(head_center[1] - R * 1.55)))
        y1 = min(h, int(math.ceil(head_center[1] + R * (4.1 if body_mode == "standing" else 3.5))))
        bw, bh = max(1, x1 - x0), max(1, y1 - y0)

        cx = float(head_center[0]) - x0
        cy = float(head_center[1]) - y0 + math.sin(breath) * 1.2
        tlx, tly = x0 - w // 2, y0 - h // 2

        body_s = make_surface(bw, bh)
        face_s = make_surface(bw, bh)
        hair_s = make_surface(bw, bh)
        light_s = make_surface(bw, bh)

        for surf in (body_s, face_s, hair_s, light_s):
            surf.getCanvas().save()
            if abs(tilt_deg) > 1e-3:
                surf.getCanvas().rotate(tilt_deg, cx, cy)

        self._draw_back_hair(body_s.getCanvas(), cx, cy, R, yaw, wind_phase, wind_strength, sun_amount)
        if include_body:
            if body_mode == "standing":
                self._draw_standing_body(body_s.getCanvas(), cx, cy, R, yaw, breath, coat_sway, sun_amount)
            else:
                self._draw_neck_and_coat(body_s.getCanvas(), cx, cy, R, yaw, breath, sun_amount)

        self._draw_head_and_ears(face_s.getCanvas(), cx, cy, R, yaw, expression, sun_amount, light_sweep)
        self._draw_face_features(face_s.getCanvas(), cx, cy, R, yaw, expression, blink, gaze)
        self._draw_front_hair(hair_s.getCanvas(), cx, cy, R, yaw, wind_phase, wind_strength, sun_amount, light_sweep)
        self._draw_light_effects(light_s.getCanvas(), cx, cy, R, sun_amount, light_sweep)

        for surf in (body_s, face_s, hair_s, light_s):
            surf.getCanvas().restore()

        return {
            "body": (body_s, tlx, tly),
            "face": (face_s, tlx, tly),
            "hair": (hair_s, tlx, tly),
            "light_effects": (light_s, tlx, tly),
        }

    def render_layers(
        self,
        size: Tuple[int, int],
        head_center: Tuple[float, float],
        head_r: float,
        yaw: float = 0.0,
        tilt_deg: float = 0.0,
        expression: str = "calm",
        blink: float = 0.0,
        gaze: Tuple[float, float] = (0.0, 0.0),
        wind_phase: float = 0.0,
        wind_strength: float = 0.35,
        breath: float = 0.0,
        sun_amount: float = 1.0,
        include_body: bool = True,
        body_mode: str = "bust",
        coat_sway: float = 0.0,
        light_sweep: Optional[float] = None,
    ) -> Dict[str, skia.Surface]:
        w, h = size
        cx = float(head_center[0])
        cy = float(head_center[1]) + math.sin(breath) * 1.2
        R = float(head_r)

        body_s = make_surface(w, h)
        face_s = make_surface(w, h)
        hair_s = make_surface(w, h)
        light_s = make_surface(w, h)

        for surf in (body_s, face_s, hair_s, light_s):
            surf.getCanvas().save()
            if abs(tilt_deg) > 1e-3:
                surf.getCanvas().rotate(tilt_deg, cx, cy)

        self._draw_back_hair(body_s.getCanvas(), cx, cy, R, yaw, wind_phase, wind_strength, sun_amount)
        if include_body:
            if body_mode == "standing":
                self._draw_standing_body(body_s.getCanvas(), cx, cy, R, yaw, breath, coat_sway, sun_amount)
            else:
                self._draw_neck_and_coat(body_s.getCanvas(), cx, cy, R, yaw, breath, sun_amount)

        self._draw_head_and_ears(face_s.getCanvas(), cx, cy, R, yaw, expression, sun_amount, light_sweep)
        self._draw_face_features(face_s.getCanvas(), cx, cy, R, yaw, expression, blink, gaze)
        self._draw_front_hair(hair_s.getCanvas(), cx, cy, R, yaw, wind_phase, wind_strength, sun_amount, light_sweep)
        self._draw_light_effects(light_s.getCanvas(), cx, cy, R, sun_amount, light_sweep)

        for surf in (body_s, face_s, hair_s, light_s):
            surf.getCanvas().restore()

        return {"body": body_s, "face": face_s, "hair": hair_s, "light_effects": light_s}

    def _head_contour(self, cx: float, cy: float, R: float, yaw: float) -> List[Tuple]:
        chin_x = yaw * 0.25
        left_w = 0.94 + yaw * 0.04
        right_w = 0.94 - yaw * 0.11
        brow_in = yaw * 0.08
        cheek_out = yaw * 0.065

        p_top = (yaw * 0.05, -1.00)
        p_tr = (right_w - brow_in, -0.02)
        p_rc = (right_w + cheek_out, 0.37)
        p_ch = (chin_x, CHIN_Y)
        p_lc = (-left_w, 0.34)
        p_tl = (-left_w + 0.02, -0.10)

        segs = [
            ("C", p_top, (right_w * 0.60, -1.00), (right_w - brow_in * 0.4, -0.58), p_tr),
            ("C", p_tr, (right_w + cheek_out * 0.9, 0.14), (right_w + cheek_out * 1.05, 0.26), p_rc),
            ("C", p_rc, (right_w * 0.84, 0.68), (chin_x + 0.33, CHIN_Y), p_ch),
            ("C", p_ch, (chin_x - 0.35, CHIN_Y), (-left_w * 0.86, 0.68), p_lc),
            ("C", p_lc, (-left_w * 1.03, 0.18), (-left_w, 0.04), p_tl),
            ("C", p_tl, (-left_w * 0.92, -0.62), (-0.56 + yaw * 0.06, -1.00), p_top),
        ]
        return _scale_segs(segs, cx, cy, R)

    def _draw_head_and_ears(
        self, canvas: skia.Canvas, cx: float, cy: float, R: float, yaw: float,
        expression: str, sun_amount: float, light_sweep: Optional[float],
    ):
        S = self.style
        lw = max(1.4, 0.023 * R)

        ear_specs = [(-0.91, 0.20, -1.0, False)]
        if yaw < 0.25:
            ear_specs.append((0.91 - yaw * 0.18, 0.20, 1.0, True))

        for ex_n, ey_n, sign, is_right in ear_specs:
            ex, ey = cx + ex_n * R, cy + ey_n * R
            ew, eh = 0.13 * R, 0.21 * R
            p_top, p_bot = (ex, ey - eh), (ex, ey + eh)
            ear_segs = [
                ("C", p_top, (ex + sign * ew * 1.15, ey - eh * 0.9), (ex + sign * ew * 1.10, ey + eh * 0.65), p_bot),
                ("C", p_bot, (ex - sign * ew * 0.45, ey + eh * 0.7), (ex - sign * ew * 0.45, ey - eh * 0.7), p_top),
            ]
            sun_ear = (is_right and S.sun_side == "right") or ((not is_right) and S.sun_side == "left")
            lit_ear = sun_ear and (light_sweep is None or light_sweep > 0.25)
            paint_cel_shape(
                canvas, ear_segs,
                base_color=S.skin_base if lit_ear else S.skin_shadow,
                rim_segments=[ear_segs[0]] if (lit_ear and sun_amount > 0.1) else (),
                rim_color=S.skin_rim, rim_width=0.03 * R,
                outline_color=S.ink_brown, outline_width=lw * 0.9,
            )

        head_segs = self._head_contour(cx, cy, R, yaw)
        sh_left = _scale_segs([
            ("C", (-0.64 + yaw * 0.12, -1.05), (-0.72 + yaw * 0.10, -0.35), (-0.68 + yaw * 0.12, 0.35), (yaw * 0.20 - 0.12, 1.05)),
            ("L", (yaw * 0.20 - 0.12, 1.05), (-1.20, 1.05)),
            ("L", (-1.20, 1.05), (-1.20, -1.05)),
            ("L", (-1.20, -1.05), (-0.64 + yaw * 0.12, -1.05)),
        ], cx, cy, R)
        bang_sh_y = -0.40 if expression == "surprised" else -0.34
        sh_bangs = _scale_segs([
            ("L", (-1.10, -1.10), (1.10, -1.10)),
            ("L", (1.10, -1.10), (1.10, bang_sh_y)),
            ("C", (1.10, bang_sh_y), (0.55, bang_sh_y + 0.05), (0.05 + yaw * 0.22, bang_sh_y + 0.04), (-0.50, bang_sh_y)),
            ("Q", (-0.80, bang_sh_y - 0.02), (-0.98, bang_sh_y - 0.06), (-1.10, bang_sh_y - 0.10)),
            ("L", (-1.10, bang_sh_y - 0.10), (-1.10, -1.10)),
        ], cx, cy, R)

        shadows = [sh_left, sh_bangs]
        if light_sweep is not None and light_sweep < 0.98:
            cut_x = 1.15 - 2.30 * light_sweep
            shadows.append(_scale_segs([
                ("L", (-1.30, -1.20), (cut_x + 0.28, -1.20)),
                ("C", (cut_x + 0.28, -1.20), (cut_x + 0.08, -0.35), (cut_x - 0.12, 0.35), (cut_x - 0.34, 1.15)),
                ("L", (cut_x - 0.34, 1.15), (-1.30, 1.15)),
                ("L", (-1.30, 1.15), (-1.30, -1.20)),
            ], cx, cy, R))

        right_w = 0.94 - yaw * 0.11
        brow_in, cheek_out, chin_x = yaw * 0.08, yaw * 0.065, yaw * 0.25
        eff_sun = sun_amount * (1.0 if light_sweep is None else min(1.0, light_sweep * 1.6))
        rim_segs = ()
        if eff_sun > 0.05:
            if S.sun_side == "right":
                p1, p2, p3, p4 = (0.30, -0.95), (right_w - brow_in, -0.02), (right_w + cheek_out, 0.37), (chin_x + 0.08, CHIN_Y)
                rim_segs = _scale_segs([
                    ("C", p1, (right_w * 0.78, -0.78), (right_w - brow_in * 0.4, -0.58), p2),
                    ("C", p2, (right_w + cheek_out * 0.9, 0.14), (right_w + cheek_out * 1.05, 0.26), p3),
                    ("C", p3, (right_w * 0.80, 0.68), (chin_x + 0.32, CHIN_Y), p4),
                ], cx, cy, R)
            else:
                left_w = 0.94 + yaw * 0.04
                rim_segs = _scale_segs([
                    ("C", (-0.30, -0.95), (-left_w * 0.82, -0.78), (-left_w, -0.25), (-left_w, 0.34)),
                    ("C", (-left_w, 0.34), (-left_w * 0.86, 0.68), (chin_x - 0.35, CHIN_Y), (chin_x - 0.08, CHIN_Y)),
                ], cx, cy, R)

        def paint_blush(c: skia.Canvas):
            mid_x = cx + yaw * 0.29 * R
            by = cy + (CHEEK_Y - (0.045 if expression in ("laughing", "scrunched") else 0.0)) * R
            alpha = 115 if expression in ("laughing", "scrunched") else (100 if expression == "surprised" else 84)
            draw_soft_blush(c, mid_x - 0.48 * R, by, 0.195 * R, 0.11 * R, S.skin_blush, max_alpha=alpha, blur_radius=0.045 * R)
            rs = 1.0 - yaw * 0.34
            draw_soft_blush(c, mid_x + (0.48 * rs - yaw * 0.04) * R, by, 0.195 * rs * R, 0.11 * R, S.skin_blush, max_alpha=alpha, blur_radius=0.045 * R)

        paint_cel_shape(
            canvas, head_segs,
            base_color=S.skin_base,
            shadow_segments=shadows,
            shadow_color=S.skin_shadow,
            rim_segments=rim_segs,
            rim_color=S.skin_rim,
            rim_width=[(0.0, 0.014 * R), (0.45, 0.040 * R), (1.0, 0.012 * R)],
            extra_clipped_fn=paint_blush,
            outline_color=S.ink_brown,
            outline_width=[(0.0, lw * 0.9), (0.35, lw * 1.05), (0.50, lw * 0.85), (0.85, lw * 1.0), (1.0, lw * 0.9)],
        )

    def _draw_face_features(
        self, canvas: skia.Canvas, cx: float, cy: float, R: float, yaw: float,
        expression: str, blink: float, gaze: Tuple[float, float],
    ):
        mid_x = cx + yaw * 0.29 * R
        eye_y = cy + EYE_Y * R
        l_ex = mid_x - (0.42 - yaw * 0.03) * R
        r_ex = mid_x + (0.42 - yaw * 0.19) * R
        l_sx, r_sx = 1.0 - yaw * 0.04, 1.0 - yaw * 0.48

        self._draw_eye(canvas, l_ex, eye_y, R, l_sx, False, expression, blink, gaze)
        self._draw_eye(canvas, r_ex, eye_y, R, r_sx, True, expression, blink, gaze)

        brow_lift = -0.075 * R if expression == "surprised" else (-0.035 * R if expression in ("laughing", "gentle_smile") else 0.0)
        brow_y = cy + BROW_Y * R + brow_lift
        self._draw_brow(canvas, l_ex, brow_y, R, l_sx, False, expression)
        self._draw_brow(canvas, r_ex, brow_y, R, r_sx, True, expression)
        self._draw_nose(canvas, mid_x, cy + NOSE_Y * R, R, yaw)
        self._draw_mouth(canvas, mid_x, cy + MOUTH_Y * R, R, yaw, expression)

    def _draw_eye(
        self, canvas: skia.Canvas, ex: float, ey: float, R: float, eye_sx: float,
        is_right: bool, expression: str, blink: float, gaze: Tuple[float, float],
    ):
        S = self.style
        s_dir = 1.0 if is_right else -1.0
        ew = 0.345 * R * eye_sx
        eh = 0.310 * R * (1.16 if expression == "surprised" else 1.0)

        if expression == "laughing" and blink < 0.5:
            arc_y = ey + 0.04 * R
            laugh_arc = [("C", (ex - s_dir * ew * 0.48, arc_y + 0.05 * R),
                          (ex - s_dir * ew * 0.16, arc_y - 0.14 * R),
                          (ex + s_dir * ew * 0.20, arc_y - 0.13 * R),
                          (ex + s_dir * ew * 0.50, arc_y + 0.06 * R))]
            stroke_tapered_bezier(canvas, laugh_arc, [(0.0, 0.022 * R), (0.5, 0.066 * R), (1.0, 0.026 * R)], S.ink_lash)
            return

        if blink >= 0.92:
            cy_b = ey + 0.07 * R
            closed_arc = [("C", (ex - s_dir * ew * 0.48, cy_b - 0.02 * R),
                           (ex - s_dir * ew * 0.16, cy_b + 0.09 * R),
                           (ex + s_dir * ew * 0.20, cy_b + 0.08 * R),
                           (ex + s_dir * ew * 0.50, cy_b - 0.03 * R))]
            stroke_tapered_bezier(canvas, closed_arc, [(0.0, 0.020 * R), (0.5, 0.054 * R), (1.0, 0.022 * R)], S.ink_lash)
            return

        open_amt = max(0.25, 1.0 - blink * 0.85)
        top_y_off = -0.52 * eh * open_amt + (1.0 - open_amt) * 0.18 * eh
        bot_y_off = 0.40 * eh if expression == "gentle_smile" else 0.46 * eh
        p_in = (ex - s_dir * ew * 0.49, ey + 0.06 * eh)
        p_out = (ex + s_dir * ew * 0.51, ey + 0.09 * eh)

        upper_seg = ("C", p_in, (ex - s_dir * ew * 0.24, ey + top_y_off * 1.06), (ex + s_dir * ew * 0.26, ey + top_y_off * 1.03), p_out)
        lower_seg = ("C", p_out, (ex + s_dir * ew * 0.26, ey + bot_y_off * 1.04), (ex - s_dir * ew * 0.20, ey + bot_y_off * 0.98), p_in)
        eye_path = segs_to_path([upper_seg, lower_seg], closed=True)

        canvas.save()
        canvas.clipPath(eye_path, doAntiAlias=True)
        canvas.drawPath(eye_path, skia.Paint(Color=sk_color(S.sclera), AntiAlias=True))

        # Cool upper sclera shadow
        sh_drop = 0.23 * eh + (1.0 - open_amt) * 0.16 * eh
        sh_band = [
            ("C", (p_in[0] - s_dir * 8, p_in[1] - 20), (ex - s_dir * ew * 0.24, ey + top_y_off - 30),
             (ex + s_dir * ew * 0.26, ey + top_y_off - 30), (p_out[0] + s_dir * 8, p_out[1] - 20)),
            ("L", (p_out[0] + s_dir * 8, p_out[1] - 20), (p_out[0] + s_dir * 8, p_out[1] + sh_drop)),
            ("C", (p_out[0] + s_dir * 8, p_out[1] + sh_drop), (ex + s_dir * ew * 0.22, ey + top_y_off + sh_drop),
             (ex - s_dir * ew * 0.22, ey + top_y_off + sh_drop), (p_in[0] - s_dir * 8, p_in[1] + sh_drop)),
            ("L", (p_in[0] - s_dir * 8, p_in[1] + sh_drop), (p_in[0] - s_dir * 8, p_in[1] - 20)),
        ]
        fill_bezier(canvas, sh_band, S.sclera_shadow)

        # Iris with native Skia gradient + dark upper band + glowing lower honey crescent
        iris_scale = 0.85 if expression == "surprised" else 1.0
        ix = ex + gaze[0] * 0.15 * ew
        iy = ey + 0.01 * eh + gaze[1] * 0.15 * eh
        ir_x, ir_y = 0.355 * ew * iris_scale, 0.455 * eh * iris_scale
        p_it, p_ir, p_ib, p_il = (ix, iy - ir_y), (ix + ir_x, iy + ir_y * 0.04), (ix, iy + ir_y), (ix - ir_x, iy + ir_y * 0.04)
        iris_segs = [
            ("C", p_it, (ix + ir_x * 0.82, iy - ir_y), (ix + ir_x, iy - ir_y * 0.48), p_ir),
            ("C", p_ir, (ix + ir_x, iy + ir_y * 0.68), (ix + ir_x * 0.62, iy + ir_y), p_ib),
            ("C", p_ib, (ix - ir_x * 0.62, iy + ir_y), (ix - ir_x, iy + ir_y * 0.68), p_il),
            ("C", p_il, (ix - ir_x, iy - ir_y * 0.48), (ix - ir_x * 0.82, iy - ir_y), p_it),
        ]
        iris_path = segs_to_path(iris_segs, closed=True)
        canvas.save()
        canvas.clipPath(iris_path, doAntiAlias=True)
        iris_grad = skia.GradientShader.MakeLinear(
            points=[(ix, iy - ir_y), (ix, iy + ir_y)],
            colors=[sk_color(S.iris_top), sk_color(S.iris_mid), sk_color(S.iris_lower), sk_color(S.iris_glow)],
            positions=[0.0, 0.48, 0.72, 1.0],
        )
        canvas.drawPath(iris_path, skia.Paint(Shader=iris_grad, AntiAlias=True))

        # Crisp dark upper iris cap + pupil
        top_cap = [
            ("L", (ix - ir_x * 1.1, iy - ir_y * 1.1), (ix + ir_x * 1.1, iy - ir_y * 1.1)),
            ("L", (ix + ir_x * 1.1, iy - ir_y * 1.1), (ix + ir_x * 1.1, iy + ir_y * 0.02)),
            ("Q", (ix + ir_x * 1.1, iy + ir_y * 0.02), (ix, iy + ir_y * 0.22), (ix - ir_x * 1.1, iy + ir_y * 0.02)),
            ("L", (ix - ir_x * 1.1, iy + ir_y * 0.02), (ix - ir_x * 1.1, iy - ir_y * 1.1)),
        ]
        fill_bezier(canvas, top_cap, S.iris_top)

        pup_scale = 0.78 if expression == "surprised" else 1.0
        pr_x, pr_y = ir_x * 0.43 * pup_scale, ir_y * 0.42 * pup_scale
        canvas.drawOval(skia.Rect.MakeLTRB(ix - pr_x, iy - ir_y * 0.02 - pr_y, ix + pr_x, iy - ir_y * 0.02 + pr_y),
                        skia.Paint(Color=sk_color(S.pupil), AntiAlias=True))
        canvas.restore()

        stroke_tapered_bezier(canvas, iris_segs, 0.017 * R, S.iris_rim)

        # Big & small highlights
        canvas.drawOval(skia.Rect.MakeLTRB(ix + ir_x * 0.13, iy - ir_y * 0.59, ix + ir_x * 0.75, iy - ir_y * 0.09),
                        skia.Paint(Color=sk_color(S.catchlight_big), AntiAlias=True))
        canvas.drawOval(skia.Rect.MakeLTRB(ix - ir_x * 0.56, iy + ir_y * 0.26, ix - ir_x * 0.27, iy + ir_y * 0.50),
                        skia.Paint(Color=sk_color(S.catchlight_small), AntiAlias=True))
        canvas.restore()

        # Thick tapered upper lid line + 2 delicate lashes
        upper_lash = ("C", (p_in[0] - s_dir * 0.02 * ew, p_in[1] + 0.02 * eh),
                      (ex - s_dir * ew * 0.24, ey + top_y_off * 1.08),
                      (ex + s_dir * ew * 0.28, ey + top_y_off * 1.04),
                      (p_out[0] + s_dir * 0.09 * ew, p_out[1] - 0.04 * eh))
        stroke_tapered_bezier(canvas, [upper_lash],
                              [(0.0, 0.022 * R), (0.28, 0.068 * R), (0.65, 0.076 * R), (0.90, 0.050 * R), (1.0, 0.014 * R)],
                              S.ink_lash)
        lash1 = [("Q", (p_out[0] + s_dir * 0.02 * ew, p_out[1] - 0.02 * eh),
                  (p_out[0] + s_dir * 0.11 * ew, p_out[1] - 0.09 * eh),
                  (p_out[0] + s_dir * 0.16 * ew, p_out[1] - 0.16 * eh))]
        stroke_tapered_bezier(canvas, lash1, [(0.0, 0.024 * R), (1.0, 0.004 * R)], S.ink_lash)

        crease_y = ey + top_y_off * 1.15 - 0.085 * R
        crease = [("Q", (ex - s_dir * ew * 0.34, crease_y + 0.03 * R), (ex, crease_y - 0.03 * R), (ex + s_dir * ew * 0.36, crease_y + 0.04 * R))]
        stroke_tapered_bezier(canvas, crease, [(0.0, 0.004 * R), (0.5, 0.012 * R), (1.0, 0.004 * R)], S.ink_soft)

    def _draw_brow(self, canvas: skia.Canvas, ex: float, by: float, R: float, eye_sx: float, is_right: bool, expression: str):
        S = self.style
        s_dir = 1.0 if is_right else -1.0
        bw = 0.25 * R * eye_sx
        if expression == "surprised":
            seg = [("Q", (ex - s_dir * bw * 0.85, by + 0.02 * R), (ex, by - 0.085 * R), (ex + s_dir * bw * 0.85, by + 0.04 * R))]
        elif expression in ("laughing", "gentle_smile"):
            seg = [("Q", (ex - s_dir * bw * 0.85, by + 0.02 * R), (ex, by - 0.055 * R), (ex + s_dir * bw * 0.85, by + 0.03 * R))]
        else:
            seg = [("Q", (ex - s_dir * bw * 0.85, by + 0.01 * R), (ex, by - 0.035 * R), (ex + s_dir * bw * 0.85, by + 0.035 * R))]
        stroke_tapered_bezier(canvas, seg, [(0.0, 0.013 * R), (0.4, 0.023 * R), (1.0, 0.008 * R)], S.ink_brow)

    def _draw_nose(self, canvas: skia.Canvas, mid_x: float, ny: float, R: float, yaw: float):
        S = self.style
        if yaw < 0.15:
            seg = [("Q", (mid_x - 0.016 * R, ny - 0.010 * R), (mid_x - 0.020 * R, ny + 0.014 * R), (mid_x + 0.008 * R, ny + 0.024 * R))]
        else:
            nx = mid_x + yaw * 0.08 * R
            seg = [("C", (nx - 0.024 * R, ny - 0.052 * R), (nx + 0.040 * R, ny - 0.004 * R),
                    (nx + 0.044 * R, ny + 0.024 * R), (nx - 0.004 * R, ny + 0.034 * R))]
        stroke_tapered_bezier(canvas, seg, [(0.0, 0.005 * R), (0.55, 0.018 * R), (1.0, 0.006 * R)], S.ink_brown)

    def _draw_mouth(self, canvas: skia.Canvas, mid_x: float, my: float, R: float, yaw: float, expression: str):
        S = self.style
        mx = mid_x + yaw * 0.03 * R
        lw = 0.018 * R
        if expression == "calm":
            seg = [("Q", (mx - 0.125 * R, my - 0.008 * R), (mx, my + 0.026 * R), (mx + 0.125 * R * (1.0 - yaw * 0.2), my - 0.010 * R))]
            stroke_tapered_bezier(canvas, seg, [(0.0, lw * 0.6), (0.5, lw), (1.0, lw * 0.6)], S.ink_brown)
        elif expression == "gentle_smile":
            seg = [("Q", (mx - 0.165 * R, my - 0.028 * R), (mx, my + 0.054 * R), (mx + 0.165 * R * (1.0 - yaw * 0.2), my - 0.030 * R))]
            stroke_tapered_bezier(canvas, seg, [(0.0, lw * 0.65), (0.5, lw * 1.12), (1.0, lw * 0.65)], S.ink_brown)
        elif expression == "surprised":
            mw, mh = 0.070 * R, 0.076 * R
            m_segs = [("C", (mx, my - mh * 0.68), (mx + mw, my - mh * 0.68), (mx + mw, my + mh * 0.78), (mx, my + mh * 0.88)),
                      ("C", (mx, my + mh * 0.88), (mx - mw, my + mh * 0.78), (mx - mw, my - mh * 0.68), (mx, my - mh * 0.68))]
            fill_bezier(canvas, m_segs, S.mouth_inner)
            stroke_tapered_bezier(canvas, m_segs, lw * 0.85, S.ink_brown)
        elif expression == "laughing":
            mw, mh = 0.22 * R, 0.155 * R
            p_l, p_r = (mx - mw, my - 0.02 * R), (mx + mw * (1.0 - yaw * 0.22), my - 0.025 * R)
            m_segs = [("Q", p_l, (mx, my + 0.015 * R), p_r),
                      ("C", p_r, (mx + mw * 0.75, my + mh * 1.15), (mx - mw * 0.75, my + mh * 1.15), p_l)]
            mp = segs_to_path(m_segs, closed=True)
            canvas.save()
            canvas.clipPath(mp, doAntiAlias=True)
            canvas.drawPath(mp, skia.Paint(Color=sk_color(S.mouth_inner), AntiAlias=True))
            fill_bezier(canvas, [("L", (p_l[0] - 5, p_l[1] - 10), (p_r[0] + 5, p_r[1] - 10)),
                                 ("L", (p_r[0] + 5, p_r[1] - 10), (p_r[0] + 5, my + 0.032 * R)),
                                 ("Q", (p_r[0] + 5, my + 0.032 * R), (mx, my + 0.052 * R), (p_l[0] - 5, my + 0.032 * R)),
                                 ("L", (p_l[0] - 5, my + 0.032 * R), (p_l[0] - 5, p_l[1] - 10))], S.teeth)
            fill_bezier(canvas, [("Q", (mx - mw * 0.65, my + mh * 0.68), (mx, my + mh * 0.36), (mx + mw * 0.65, my + mh * 0.68)),
                                 ("L", (mx + mw * 0.65, my + mh * 0.68), (mx + mw * 0.65, my + mh * 1.3)),
                                 ("L", (mx + mw * 0.65, my + mh * 1.3), (mx - mw * 0.65, my + mh * 1.3)),
                                 ("L", (mx - mw * 0.65, my + mh * 1.3), (mx - mw * 0.65, my + mh * 0.68))], S.tongue)
            canvas.restore()
            stroke_tapered_bezier(canvas, m_segs, [(0.0, lw * 0.9), (0.5, lw * 1.05), (1.0, lw * 0.9)], S.ink_brown)

    def _draw_back_hair(self, canvas: skia.Canvas, cx: float, cy: float, R: float, yaw: float,
                        wind_phase: float, wind_strength: float, sun_amount: float):
        S = self.style
        sway = math.sin(wind_phase) * 0.07 * wind_strength
        drift = -0.05 * wind_strength
        lw = max(1.4, 0.025 * R)
        lx, rx, tip_y = -1.12 + drift + sway, 1.09 - yaw * 0.16 + drift * 0.4 + sway * 0.5, 0.88
        p_crown, p_r_mid, p_r_tip = (0.04 * yaw, -1.18), (rx, 0.25), (0.52 - 0.12 * yaw, tip_y)
        p_l_tip, p_l_mid = (-0.54 + drift, tip_y + 0.02), (lx, 0.20)

        segs = _scale_segs([
            ("C", p_crown, (0.82 - 0.10 * yaw, -1.14), (1.13 - 0.14 * yaw, -0.58), p_r_mid),
            ("C", p_r_mid, (rx + 0.05, 0.62), (rx - 0.12, tip_y + 0.05), p_r_tip),
            ("L", p_r_tip, p_l_tip),
            ("C", p_l_tip, (lx - 0.04, tip_y + 0.06), (lx - 0.08, 0.55), p_l_mid),
            ("C", p_l_mid, (-1.14, -0.60), (-0.76, -1.16), p_crown),
        ], cx, cy, R)
        sh_segs = _scale_segs([
            ("L", (-1.50, -1.35), (-0.42 + yaw * 0.14, -1.35)),
            ("C", (-0.42 + yaw * 0.14, -1.35), (-0.58 + yaw * 0.12, -0.35), (-0.54, 0.45), (-0.36, 1.15)),
            ("L", (-0.36, 1.15), (-1.50, 1.15)),
            ("L", (-1.50, 1.15), (-1.50, -1.35)),
        ], cx, cy, R)
        rim = _scale_segs([
            ("C", (0.20, -1.16), (0.86 - 0.10 * yaw, -1.09), (1.12 - 0.14 * yaw, -0.55), p_r_mid),
            ("C", p_r_mid, (rx + 0.04, 0.58), (rx - 0.10, tip_y + 0.02), (0.64 - 0.12 * yaw, tip_y)),
        ], cx, cy, R) if sun_amount > 0.05 else ()
        paint_cel_shape(canvas, segs, base_color=S.hair_base, shadow_segments=[sh_segs], shadow_color=S.hair_shadow,
                        rim_segments=rim, rim_color=S.hair_rim, rim_width=0.040 * R, outline_color=S.ink_brown, outline_width=lw)

    def _draw_front_hair(self, canvas: skia.Canvas, cx: float, cy: float, R: float, yaw: float,
                         wind_phase: float, wind_strength: float, sun_amount: float, light_sweep: Optional[float]):
        S = self.style
        lw = max(1.4, 0.023 * R)
        mid = yaw * 0.29
        sway = math.sin(wind_phase) * 0.055 * wind_strength
        drift = -0.045 * wind_strength
        part_x, r_side_x, l_side_x = mid + 0.14, 1.04 - yaw * 0.15, -1.04 + drift

        p_crown, p_r_mid, p_r_tip, p_r_inner = (part_x, -1.17), (r_side_x + 0.02, 0.36), (0.76 - yaw * 0.20 + drift * 0.4, 0.90), (0.78 - yaw * 0.16, -0.22)
        b1_t, b1_u = (0.56 - yaw * 0.11, -0.24), (0.50 - yaw * 0.09, -0.43)
        b2_t, b2_u = (0.31 + mid * 0.45, -0.20), (0.21 + mid * 0.40, -0.45)
        b3_t, b3_u = (-0.08 + mid * 0.35 + drift * 0.4, -0.18), (-0.20 + mid * 0.25, -0.46)
        b4_t, b4_u = (-0.54 + drift * 0.4, -0.24), (-0.73, -0.35)
        p_l_tip, p_l_mid = (-0.74 + drift + sway, 0.92), (l_side_x, -0.14)

        segs = _scale_segs([
            ("C", p_crown, (0.86 - yaw * 0.12, -1.13), (r_side_x + 0.08, -0.58), p_r_mid),
            ("C", p_r_mid, (r_side_x - 0.04, 0.66), (r_side_x - 0.18, 0.88), p_r_tip),
            ("C", p_r_tip, (0.90 - yaw * 0.18, 0.48), (0.88 - yaw * 0.16, 0.05), p_r_inner),
            ("Q", p_r_inner, (0.68 - yaw * 0.14, -0.16), b1_t), ("Q", b1_t, (0.56 - yaw * 0.10, -0.35), b1_u),
            ("Q", b1_u, (0.43 - yaw * 0.06, -0.25), b2_t), ("Q", b2_t, (0.29 + mid * 0.45, -0.38), b2_u),
            ("Q", b2_u, (0.06 + mid * 0.35, -0.22), b3_t), ("Q", b3_t, (-0.11 + mid * 0.30, -0.38), b3_u),
            ("Q", b3_u, (-0.40 + drift * 0.4, -0.24), b4_t), ("Q", b4_t, (-0.60, -0.38), b4_u),
            ("C", b4_u, (-0.86, 0.02), (-0.86 + drift * 0.5, 0.50), p_l_tip),
            ("C", p_l_tip, (-0.98 + drift + sway, 0.80), (l_side_x - 0.06, 0.44), p_l_mid),
            ("C", p_l_mid, (-1.04, -0.72), (-0.64, -1.17), p_crown),
        ], cx, cy, R)

        sh_left = _scale_segs([
            ("L", (-1.30, -1.30), (-0.38 + yaw * 0.14, -1.30)),
            ("C", (-0.38 + yaw * 0.14, -1.30), (-0.66 + yaw * 0.12, -0.58), (-0.70, 0.25), (-0.52, 1.05)),
            ("L", (-0.52, 1.05), (-1.30, 1.05)),
            ("L", (-1.30, 1.05), (-1.30, -1.30)),
        ], cx, cy, R)

        def paint_sheen(c: skia.Canvas):
            p_b1, p_b2 = (-0.42 + mid * 0.3, -0.56), (0.68 - yaw * 0.12, -0.52)
            band1 = _scale_segs([
                ("C", p_b1, (-0.08 + mid * 0.3, -0.70), (0.34 + mid * 0.2, -0.68), p_b2),
                ("C", p_b2, (0.62 - yaw * 0.12, -0.42), (0.30 + mid * 0.2, -0.54), (-0.10 + mid * 0.3, -0.56)),
                ("Q", (-0.10 + mid * 0.3, -0.56), (-0.30 + mid * 0.3, -0.52), p_b1),
            ], cx, cy, R)
            fill_bezier(c, band1, S.hair_sheen)

        rim = ()
        if sun_amount > 0.05:
            if S.sun_side == "right":
                rim = _scale_segs([
                    ("C", p_crown, (0.84 - yaw * 0.12, -1.11), (r_side_x + 0.06, -0.56), p_r_mid),
                    ("C", p_r_mid, (r_side_x - 0.03, 0.62), (r_side_x - 0.14, 0.84), p_r_tip),
                ], cx, cy, R)
            else:
                rim = _scale_segs([("C", p_l_mid, (-1.04, -0.72), (-0.64, -1.17), p_crown)], cx, cy, R)

        paint_cel_shape(canvas, segs, base_color=S.hair_base, shadow_segments=[sh_left], shadow_color=S.hair_shadow,
                        rim_segments=rim, rim_color=S.hair_rim, rim_width=[(0.0, 0.015 * R), (0.45, 0.044 * R), (1.0, 0.014 * R)],
                        extra_clipped_fn=paint_sheen, outline_color=S.ink_brown, outline_width=lw)

        # Loose wind strands
        stroke_tapered_bezier(canvas, _scale_segs([
            ("C", (-0.94, -0.20), (-1.13 + drift * 1.4 + sway * 1.2, 0.05),
             (-1.16 + drift * 1.8 + sway * 1.6, 0.40), (-0.98 + drift * 2.0 + sway * 1.8, 0.72))
        ], cx, cy, R), [(0.0, 0.022 * R), (0.45, 0.014 * R), (1.0, 0.004 * R)], S.hair_shadow)
        stroke_tapered_bezier(canvas, _scale_segs([
            ("C", (part_x - 0.06, -1.13), (-0.18 + drift * 1.2, -1.25 - 0.03 * wind_strength),
             (-0.40 + drift * 1.6 + sway, -1.22), (-0.50 + drift * 1.9 + sway * 1.2, -1.14))
        ], cx, cy, R), [(0.0, 0.020 * R), (0.5, 0.013 * R), (1.0, 0.004 * R)], S.hair_base)

    def _draw_neck_and_coat(self, canvas: skia.Canvas, cx: float, cy: float, R: float, yaw: float, breath: float, sun_amount: float):
        S = self.style
        lw = max(1.4, 0.023 * R)
        b_lift = math.sin(breath) * 0.012 * R
        neck_x = yaw * 0.06

        neck_segs = _scale_segs([
            ("L", (neck_x - 0.175, 0.76), (neck_x + 0.175, 0.76)),
            ("C", (neck_x + 0.175, 0.76), (neck_x + 0.165, 1.00), (neck_x + 0.20, 1.15), (neck_x + 0.27, 1.24)),
            ("L", (neck_x + 0.27, 1.24), (neck_x - 0.27, 1.24)),
            ("C", (neck_x - 0.27, 1.24), (neck_x - 0.20, 1.15), (neck_x - 0.165, 1.00), (neck_x - 0.175, 0.76)),
        ], cx, cy, R)
        paint_cel_shape(canvas, neck_segs, base_color=S.skin_base,
                        shadow_segments=[_scale_segs([("L", (neck_x - 0.4, 0.72), (neck_x + 0.35, 0.72)),
                                                      ("L", (neck_x + 0.35, 0.72), (neck_x + 0.35, 1.02)),
                                                      ("L", (neck_x + 0.35, 1.02), (neck_x - 0.4, 1.02)),
                                                      ("L", (neck_x - 0.4, 1.02), (neck_x - 0.4, 0.72))], cx, cy, R)],
                        shadow_color=S.skin_shadow, outline_color=S.ink_brown, outline_width=lw * 0.9)

        hood_segs = _scale_segs([
            ("C", (-0.64, 1.02), (-0.88, 1.08), (-0.98, 1.28), (-0.90, 1.46)),
            ("L", (-0.90, 1.46), (0.94 - yaw * 0.12, 1.46)),
            ("C", (0.94 - yaw * 0.12, 1.46), (1.02 - yaw * 0.12, 1.28), (0.90 - yaw * 0.12, 1.08), (0.64 - yaw * 0.10, 1.02)),
            ("L", (0.64 - yaw * 0.10, 1.02), (-0.64, 1.02)),
        ], cx, cy + b_lift, R)
        paint_cel_shape(canvas, hood_segs, base_color=S.coat_hood_in, outline_color=S.ink_brown, outline_width=lw)

        coat_segs = _scale_segs([
            ("C", (-0.42, 1.12), (-0.98, 1.22), (-1.44, 1.78), (-1.82, 3.70)),
            ("L", (-1.82, 3.70), (1.76 - yaw * 0.16, 3.70)),
            ("C", (1.76 - yaw * 0.16, 3.70), (1.42 - yaw * 0.16, 1.78), (0.96 - yaw * 0.12, 1.22), (0.42 - yaw * 0.06, 1.12)),
            ("Q", (0.42 - yaw * 0.06, 1.12), (neck_x, 1.26), (-0.42, 1.12)),
        ], cx, cy + b_lift, R)
        coat_sh = _scale_segs([
            ("L", (-2.0, 1.0), (-0.42 + yaw * 0.14, 1.0)),
            ("C", (-0.42 + yaw * 0.14, 1.0), (-0.70 + yaw * 0.16, 1.55), (-0.84 + yaw * 0.16, 2.55), (-0.92 + yaw * 0.16, 3.80)),
            ("L", (-0.92 + yaw * 0.16, 3.80), (-2.0, 3.80)),
            ("L", (-2.0, 3.80), (-2.0, 1.0)),
        ], cx, cy + b_lift, R)
        coat_rim = _scale_segs([
            ("C", (0.44 - yaw * 0.06, 1.14), (0.96 - yaw * 0.12, 1.24), (1.40 - yaw * 0.16, 1.78), (1.74 - yaw * 0.16, 3.65)),
        ], cx, cy + b_lift, R) if (sun_amount > 0.05 and S.sun_side == "right") else ()
        paint_cel_shape(canvas, coat_segs, base_color=S.coat_base, shadow_segments=[coat_sh], shadow_color=S.coat_shadow,
                        rim_segments=coat_rim, rim_color=S.coat_rim, rim_width=0.050 * R, outline_color=S.ink_brown, outline_width=lw)

        placket_x = cx + (neck_x + yaw * 0.14) * R
        collar_l = _scale_segs([("C", (-0.44, 1.10), (-0.56, 1.26), (-0.36, 1.44), (neck_x + yaw * 0.14 - 0.02, 1.38)),
                                ("Q", (neck_x + yaw * 0.14 - 0.02, 1.38), (-0.20, 1.22), (-0.44, 1.10))], cx, cy + b_lift, R)
        paint_cel_shape(canvas, collar_l, base_color=S.coat_shadow, outline_color=S.ink_brown, outline_width=lw * 0.9)
        collar_r = _scale_segs([("C", (0.44 - yaw * 0.06, 1.10), (0.56 - yaw * 0.08, 1.26), (0.38 - yaw * 0.04, 1.44), (neck_x + yaw * 0.14 + 0.02, 1.38)),
                                ("Q", (neck_x + yaw * 0.14 + 0.02, 1.38), (0.20 + neck_x, 1.22), (0.44 - yaw * 0.06, 1.10))], cx, cy + b_lift, R)
        paint_cel_shape(canvas, collar_r, base_color=S.coat_base, outline_color=S.ink_brown, outline_width=lw * 0.9)

        stroke_tapered_bezier(canvas, [("L", (placket_x, cy + 1.38 * R + b_lift), (placket_x, cy + 3.70 * R + b_lift))], lw * 0.75, S.ink_brown)
        btn_y = cy + 1.62 * R + b_lift
        btn_rect = skia.Rect.MakeLTRB(placket_x - 0.105 * R, btn_y - 0.035 * R, placket_x + 0.105 * R, btn_y + 0.035 * R)
        canvas.drawOval(btn_rect, skia.Paint(Color=sk_color(S.toggle_brown), AntiAlias=True))
        canvas.drawOval(btn_rect, skia.Paint(Color=sk_color(S.ink_brown), Style=skia.Paint.kStroke_Style, StrokeWidth=lw * 0.65, AntiAlias=True))

    def _draw_standing_body(self, canvas: skia.Canvas, cx: float, cy: float, R: float, yaw: float, breath: float, coat_sway: float, sun_amount: float):
        # Compact full-body fallback using _draw_neck_and_coat + hem
        self._draw_neck_and_coat(canvas, cx, cy, R, yaw, breath, sun_amount)

    def _draw_light_effects(self, canvas: skia.Canvas, cx: float, cy: float, R: float, sun_amount: float, light_sweep: Optional[float]):
        eff = sun_amount * (1.0 if light_sweep is None else light_sweep)
        if eff <= 0.05:
            return
        sx = cx + (0.80 if self.style.sun_side == "right" else -0.80) * R
        draw_soft_blush(canvas, sx, cy - 0.45 * R, 0.72 * R, 0.90 * R, self.style.skin_rim,
                        max_alpha=int(round(32 * eff)), blur_radius=0.20 * R)
