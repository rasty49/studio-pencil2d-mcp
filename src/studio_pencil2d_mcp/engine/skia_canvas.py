"""
Native Skia vector/Bezier canvas helpers for studio-pencil2d-mcp.
Replaces CPU 4x-supersampled Pillow drawing with single-pass anti-aliased Skia paths,
native clipping, Gaussian mask filters, gradients, and C++ PNG encoding.
"""

import math
from typing import Callable, List, Optional, Sequence, Tuple, Union
import numpy as np
import skia

Pt = Tuple[float, float]
RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]


def sk_color(col: Union[RGB, RGBA], alpha: Optional[int] = None) -> int:
    if len(col) == 4:
        r, g, b, a = col
        return skia.Color(int(r), int(g), int(b), int(a if alpha is None else alpha))
    r, g, b = col
    return skia.Color(int(r), int(g), int(b), 255 if alpha is None else int(alpha))


def make_surface(w: int, h: int) -> skia.Surface:
    """Create a raster RGBA8888 surface whose array layout matches FFmpeg `-pix_fmt rgba`."""
    info = skia.ImageInfo.Make(
        int(w), int(h),
        skia.ColorType.kRGBA_8888_ColorType,
        skia.AlphaType.kPremul_AlphaType,
    )
    surf = skia.Surface.MakeRaster(info)
    surf.getCanvas().clear(skia.ColorTRANSPARENT)
    return surf


def surface_to_png_bytes(surf: skia.Surface) -> bytes:
    img = surf.makeImageSnapshot()
    data = img.encodeToData(skia.EncodedImageFormat.kPNG, 100)
    return bytes(data)


def surface_crop_and_encode(surf: skia.Surface, full_w: int, full_h: int) -> Tuple[bytes, int, int]:
    """
    Find tight opaque/translucent bounding box via numpy alpha check (<1ms),
    crop via Skia snapshot, and encode to PNG bytes. Returns (png_bytes, top_left_x, top_left_y).
    """
    arr = surf.toarray()
    alpha = arr[:, :, 3]
    ys = np.any(alpha > 0, axis=1)
    if not np.any(ys):
        tiny = make_surface(1, 1)
        return surface_to_png_bytes(tiny), -full_w // 2, -full_h // 2

    xs = np.any(alpha > 0, axis=0)
    y_idx = np.flatnonzero(ys)
    x_idx = np.flatnonzero(xs)
    x0, x1 = int(x_idx[0]), int(x_idx[-1]) + 1
    y0, y1 = int(y_idx[0]), int(y_idx[-1]) + 1

    if x0 == 0 and y0 == 0 and x1 == full_w and y1 == full_h:
        return surface_to_png_bytes(surf), -full_w // 2, -full_h // 2

    rect = skia.IRect.MakeLTRB(x0, y0, x1, y1)
    snap = surf.makeImageSnapshot(rect)
    data = snap.encodeToData(skia.EncodedImageFormat.kPNG, 100)
    return bytes(data), x0 - full_w // 2, y0 - full_h // 2


def segs_to_path(segments: Sequence[Tuple], closed: bool = False) -> skia.Path:
    """Convert ('C', ...), ('Q', ...), ('L', ...) segments into a native Skia Path."""
    path = skia.Path()
    if not segments:
        return path
    first = segments[0]
    path.moveTo(first[1][0], first[1][1])
    for seg in segments:
        kind = seg[0]
        if kind == "C":
            _, _, p1, p2, p3 = seg
            path.cubicTo(p1[0], p1[1], p2[0], p2[1], p3[0], p3[1])
        elif kind == "Q":
            _, _, p1, p2 = seg
            path.quadTo(p1[0], p1[1], p2[0], p2[1])
        elif kind == "L":
            _, _, p1 = seg
            path.lineTo(p1[0], p1[1])
        else:
            raise ValueError(f"Unknown segment type: {kind}")
    if closed:
        path.close()
    return path


def _sample_segments(segments: Sequence[Tuple], steps_per_seg: int = 24) -> List[Pt]:
    pts: List[Pt] = []
    for idx, seg in enumerate(segments):
        kind = seg[0]
        if kind == "C":
            _, p0, p1, p2, p3 = seg
            s = []
            for i in range(steps_per_seg + 1):
                t = i / float(steps_per_seg)
                u = 1.0 - t
                uu, tt = u * u, t * t
                uuu, ttt = uu * u, tt * t
                s.append((
                    uuu * p0[0] + 3 * uu * t * p1[0] + 3 * u * tt * p2[0] + ttt * p3[0],
                    uuu * p0[1] + 3 * uu * t * p1[1] + 3 * u * tt * p2[1] + ttt * p3[1],
                ))
        elif kind == "Q":
            _, p0, p1, p2 = seg
            s = []
            for i in range(steps_per_seg + 1):
                t = i / float(steps_per_seg)
                u = 1.0 - t
                s.append((
                    u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1],
                ))
        elif kind == "L":
            s = [seg[1], seg[2]]
        else:
            raise ValueError(f"Unknown segment type: {kind}")
        if idx > 0 and pts:
            pts.extend(s[1:])
        else:
            pts.extend(s)
    return pts


def _interp_width(t: float, profile: Sequence[Tuple[float, float]]) -> float:
    if t <= profile[0][0]:
        return profile[0][1]
    if t >= profile[-1][0]:
        return profile[-1][1]
    for i in range(len(profile) - 1):
        t0, w0 = profile[i]
        t1, w1 = profile[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0)
            return w0 + (w1 - w0) * u
    return profile[-1][1]


def stroke_tapered_bezier(
    canvas: skia.Canvas,
    segments: Sequence[Tuple],
    width_profile: Union[float, Sequence[Tuple[float, float]]],
    color: Union[RGB, RGBA],
    steps_per_seg: int = 24,
    round_caps: bool = True,
):
    """Stroke Bezier segments with constant or variable tapered ribbon width using Skia."""
    if isinstance(width_profile, (int, float)):
        path = segs_to_path(segments, closed=False)
        paint = skia.Paint(
            Color=sk_color(color),
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=float(width_profile),
            StrokeCap=skia.Paint.kRound_Cap if round_caps else skia.Paint.kButt_Cap,
            StrokeJoin=skia.Paint.kRound_Join,
            AntiAlias=True,
        )
        canvas.drawPath(path, paint)
        return

    pts = _sample_segments(segments, steps_per_seg=steps_per_seg)
    if len(pts) < 2:
        return
    clean: List[Pt] = [pts[0]]
    for p in pts[1:]:
        if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-4:
            clean.append(p)
    if len(clean) < 2:
        return

    cum = [0.0]
    for i in range(1, len(clean)):
        cum.append(cum[-1] + math.hypot(clean[i][0] - clean[i - 1][0], clean[i][1] - clean[i - 1][1]))
    total_len = max(1e-6, cum[-1])

    left_pts: List[Pt] = []
    right_pts: List[Pt] = []
    half_widths: List[float] = []

    for i, p in enumerate(clean):
        t = cum[i] / total_len
        hw = max(0.15, _interp_width(t, width_profile) * 0.5)
        half_widths.append(hw)
        if i == 0:
            tx, ty = clean[1][0] - clean[0][0], clean[1][1] - clean[0][1]
        elif i == len(clean) - 1:
            tx, ty = clean[-1][0] - clean[-2][0], clean[-1][1] - clean[-2][1]
        else:
            tx, ty = clean[i + 1][0] - clean[i - 1][0], clean[i + 1][1] - clean[i - 1][1]
        norm = max(1e-6, math.hypot(tx, ty))
        nx, ny = -ty / norm, tx / norm
        left_pts.append((p[0] + nx * hw, p[1] + ny * hw))
        right_pts.append((p[0] - nx * hw, p[1] - ny * hw))

    poly = left_pts + list(reversed(right_pts))
    ribbon = skia.Path()
    ribbon.moveTo(poly[0][0], poly[0][1])
    for px, py in poly[1:]:
        ribbon.lineTo(px, py)
    ribbon.close()

    paint = skia.Paint(Color=sk_color(color), Style=skia.Paint.kFill_Style, AntiAlias=True)
    canvas.drawPath(ribbon, paint)
    if round_caps:
        for p, hw in ((clean[0], half_widths[0]), (clean[-1], half_widths[-1])):
            if hw > 0.4:
                canvas.drawCircle(p[0], p[1], hw, paint)


def fill_bezier(canvas: skia.Canvas, segments: Sequence[Tuple], color: Union[RGB, RGBA], closed: bool = True):
    path = segs_to_path(segments, closed=closed)
    paint = skia.Paint(Color=sk_color(color), Style=skia.Paint.kFill_Style, AntiAlias=True)
    canvas.drawPath(path, paint)


def draw_soft_blush(
    canvas: skia.Canvas,
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    color: RGB,
    max_alpha: int = 92,
    blur_radius: float = 8.0,
):
    paint = skia.Paint(
        Color=sk_color(color, alpha=max_alpha),
        Style=skia.Paint.kFill_Style,
        AntiAlias=True,
        MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, float(blur_radius)),
    )
    canvas.drawOval(skia.Rect.MakeLTRB(cx - rx, cy - ry, cx + rx, cy + ry), paint)


def paint_cel_shape(
    canvas: skia.Canvas,
    shape_segments: Sequence[Tuple],
    base_color: RGB,
    shadow_segments: Sequence[Sequence[Tuple]] = (),
    shadow_color: RGB = (0, 0, 0),
    rim_segments: Sequence[Tuple] = (),
    rim_color: RGB = (255, 255, 255),
    rim_width: Union[float, Sequence[Tuple[float, float]]] = 2.0,
    extra_clipped_fn: Optional[Callable[[skia.Canvas], None]] = None,
    outline_color: RGB = (66, 41, 31),
    outline_width: Union[float, Sequence[Tuple[float, float]]] = 1.5,
):
    """
    Single-pass native Skia cel-shaded shape:
    clipPath(antiAlias=True) -> base fill -> cel shadows -> custom interior -> sun rim -> restore -> outline.
    """
    shape_path = segs_to_path(shape_segments, closed=True)
    canvas.save()
    canvas.clipPath(shape_path, doAntiAlias=True)

    canvas.drawPath(shape_path, skia.Paint(Color=sk_color(base_color), Style=skia.Paint.kFill_Style, AntiAlias=True))

    if shadow_segments:
        sh_paint = skia.Paint(Color=sk_color(shadow_color), Style=skia.Paint.kFill_Style, AntiAlias=True)
        for sh_seg in shadow_segments:
            canvas.drawPath(segs_to_path(sh_seg, closed=True), sh_paint)

    if extra_clipped_fn is not None:
        extra_clipped_fn(canvas)

    if rim_segments:
        stroke_tapered_bezier(canvas, rim_segments, rim_width, rim_color)

    canvas.restore()

    if outline_width:
        stroke_tapered_bezier(canvas, shape_segments, outline_width, outline_color, round_caps=True)
