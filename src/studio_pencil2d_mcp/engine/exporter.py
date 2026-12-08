"""
Zero-disk-temp raw-pipe FFmpeg exporter with Skia image caching,
native Camera Layer interpolation, and held-frame byte caching.
"""

import os
import shutil
import subprocess
import tempfile
from typing import Dict, List, Optional, Tuple
import skia

from .pclx import Pencil2DProject
from .skia_canvas import make_surface


def _interpolate_camera(cam_frames: Dict[int, Dict[str, float]], frame_num: int) -> Tuple[float, float, float, float]:
    """Linearly interpolate camera (dx, dy, scale, rotation) across keyframes."""
    if not cam_frames:
        return (0.0, 0.0, 1.0, 0.0)
    keys = sorted(cam_frames.keys())
    if frame_num <= keys[0]:
        c = cam_frames[keys[0]]
        return (c.get("dx", 0.0), c.get("dy", 0.0), c.get("s", 1.0), c.get("r", 0.0))
    if frame_num >= keys[-1]:
        c = cam_frames[keys[-1]]
        return (c.get("dx", 0.0), c.get("dy", 0.0), c.get("s", 1.0), c.get("r", 0.0))

    prev_k = keys[0]
    next_k = keys[-1]
    for i in range(len(keys) - 1):
        if keys[i] <= frame_num <= keys[i + 1]:
            prev_k, next_k = keys[i], keys[i + 1]
            break

    c0 = cam_frames[prev_k]
    c1 = cam_frames[next_k]
    t = (frame_num - prev_k) / float(max(1, next_k - prev_k))
    return (
        c0.get("dx", 0.0) + (c1.get("dx", 0.0) - c0.get("dx", 0.0)) * t,
        c0.get("dy", 0.0) + (c1.get("dy", 0.0) - c0.get("dy", 0.0)) * t,
        c0.get("s", 1.0) + (c1.get("s", 1.0) - c0.get("s", 1.0)) * t,
        c0.get("r", 0.0) + (c1.get("r", 0.0) - c0.get("r", 0.0)) * t,
    )


def _active_keyframe(frames: Dict[int, dict], frame_num: int) -> Optional[int]:
    active = None
    for k in sorted(frames.keys()):
        if k <= frame_num:
            active = k
        else:
            break
    return active


def export_video(
    project: Pencil2DProject,
    output_path: str,
    start_frame: int = 1,
    end_frame: Optional[int] = None,
    fps: Optional[int] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
    crf: int = 18,
) -> Dict[str, any]:
    """
    Composite all visible layers using Skia and pipe raw RGBA frames directly
    into FFmpeg stdin (zero intermediate PNG disk writes, instant held frames).
    """
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH")

    w = int(width or project.width)
    h = int(height or project.height)
    use_fps = int(fps or project.fps or 24)
    max_f = max([max(l["frames"].keys()) for l in project.layers if l["frames"]] or [1])
    s_f = max(1, int(start_frame))
    e_f = max(s_f, int(end_frame or max_f))

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    # Pre-decode unique PNG assets into Skia Images once
    image_cache: Dict[str, skia.Image] = {}
    visible_bitmap_layers = [l for l in reversed(project.layers) if l["type"] == 1 and l.get("visible", True)]
    for l in visible_bitmap_layers:
        for f_idx, fd in l["frames"].items():
            cache_key = fd.get("src") or f"{l['id']}_{f_idx}"
            if cache_key not in image_cache and fd.get("bytes"):
                sk_data = skia.Data.MakeWithCopy(fd["bytes"])
                sk_img = skia.Image.MakeFromEncoded(sk_data)
                if sk_img is not None:
                    image_cache[cache_key] = sk_img

    cam_layer = next((l for l in project.layers if l["type"] == 5 and l.get("visible", True)), None)
    cam_frames = cam_layer["frames"] if cam_layer else {}

    surf = make_surface(w, h)
    canvas = surf.getCanvas()
    sampling_linear = skia.SamplingOptions(skia.FilterMode.kLinear)
    sampling_fast = skia.SamplingOptions(skia.FilterMode.kNearest)

    cmd = [
        ffmpeg_bin, "-y",
        "-f", "rawvideo",
        "-pix_fmt", "rgba",
        "-s", f"{w}x{h}",
        "-r", str(use_fps),
        "-i", "-",
        "-c:v", "libx264",
        "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        os.path.abspath(output_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    prev_sig = None
    prev_raw: Optional[bytes] = None
    rendered_unique = 0
    held_reused = 0

    try:
        for f_num in range(s_f, e_f + 1):
            cam = _interpolate_camera(cam_frames, f_num)
            active_entries: List[Tuple[str, int, int, float]] = []
            sig_parts: List[Tuple] = [cam]

            for l in visible_bitmap_layers:
                kf = _active_keyframe(l["frames"], f_num)
                if kf is None:
                    continue
                fd = l["frames"][kf]
                cache_key = fd.get("src") or f"{l['id']}_{kf}"
                if cache_key in image_cache:
                    tlx = int(fd.get("top_left_x", -project.width // 2))
                    tly = int(fd.get("top_left_y", -project.height // 2))
                    op = float(fd.get("opacity", 1.0))
                    active_entries.append((cache_key, tlx, tly, op))
                    sig_parts.append((l["id"], cache_key, tlx, tly, op))

            sig = tuple(sig_parts)
            if sig == prev_sig and prev_raw is not None:
                proc.stdin.write(prev_raw)
                held_reused += 1
                continue

            canvas.clear(skia.Color(0, 0, 0, 255))
            canvas.save()
            dx, dy, scale, rot = cam
            if (w, h) != (project.width, project.height):
                canvas.scale(w / float(project.width), h / float(project.height))
            if dx != 0.0 or dy != 0.0 or scale != 1.0 or rot != 0.0:
                canvas.translate(project.width * 0.5 + dx, project.height * 0.5 + dy)
                if rot != 0.0:
                    canvas.rotate(rot)
                if scale != 1.0:
                    canvas.scale(scale, scale)
                canvas.translate(-project.width * 0.5, -project.height * 0.5)

            has_cam_xform = (dx != 0.0 or dy != 0.0 or scale != 1.0 or rot != 0.0 or (w, h) != (project.width, project.height))
            samp = sampling_linear if has_cam_xform else sampling_fast
            for cache_key, tlx, tly, op in active_entries:
                px = tlx + project.width * 0.5
                py = tly + project.height * 0.5
                paint = skia.Paint(Alphaf=op) if op < 0.999 else None
                canvas.drawImage(image_cache[cache_key], px, py, samp, paint)

            canvas.restore()
            raw_bytes = memoryview(surf.toarray()).tobytes()
            proc.stdin.write(raw_bytes)
            prev_sig = sig
            prev_raw = raw_bytes
            rendered_unique += 1
    finally:
        proc.stdin.close()

    stderr_bytes = proc.stderr.read() if proc.stderr else b""
    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg export failed ({ret}): {stderr_bytes.decode('utf-8', errors='replace')}")

    return {
        "status": "success",
        "output_path": output_path,
        "frames_total": e_f - s_f + 1,
        "unique_composites": rendered_unique,
        "held_frames_reused": held_reused,
        "fps": use_fps,
        "resolution": f"{w}x{h}",
    }


def concat_videos(mp4_paths: List[str], output_path: str, fps: int = 24) -> str:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH")
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
        list_path = tf.name
        for p in mp4_paths:
            tf.write(f"file '{os.path.abspath(p).replace(chr(92), '/')}'\n")
    try:
        subprocess.run(
            [ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", list_path,
             "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(fps), output_path],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
    finally:
        if os.path.exists(list_path):
            os.remove(list_path)
    return output_path
