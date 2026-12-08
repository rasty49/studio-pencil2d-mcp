"""Fast contact-sheet generator from .pclx projects (Skia) or .mp4 videos (FFmpeg)."""

import os
import shutil
import subprocess
import tempfile
from typing import Dict, List
from PIL import Image, ImageDraw, ImageFont
import skia

from .exporter import _active_keyframe, _interpolate_camera
from .pclx import Pencil2DProject
from .skia_canvas import make_surface


def make_contact_sheet_from_pclx(
    project: Pencil2DProject,
    output_png: str,
    count: int = 8,
    cols: int = 4,
) -> Dict[str, any]:
    """Composite only the `count` sampled frames directly via Skia into a contact sheet."""
    max_f = max([max(l["frames"].keys()) for l in project.layers if l["frames"]] or [1])
    sample_frames = [
        max(1, min(max_f, int(round(1 + i * (max_f - 1) / max(1, count - 1)))))
        for i in range(count)
    ]

    visible_layers = [l for l in reversed(project.layers) if l["type"] == 1 and l.get("visible", True)]
    cam_layer = next((l for l in project.layers if l["type"] == 5 and l.get("visible", True)), None)
    cam_frames = cam_layer["frames"] if cam_layer else {}

    image_cache: Dict[str, skia.Image] = {}
    surf = make_surface(project.width, project.height)
    canvas = surf.getCanvas()

    tw, th = 640, int(round(640 * project.height / max(1, project.width)))
    rows = (count + cols - 1) // cols
    sheet = Image.new("RGB", (tw * cols, th * rows), (28, 30, 36))
    draw = ImageDraw.Draw(sheet)

    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 20)
    except OSError:
        font = ImageFont.load_default()

    for idx, f_num in enumerate(sample_frames):
        canvas.clear(skia.Color(0, 0, 0, 255))
        canvas.save()
        dx, dy, scale, rot = _interpolate_camera(cam_frames, f_num)
        if dx != 0.0 or dy != 0.0 or scale != 1.0 or rot != 0.0:
            canvas.translate(project.width * 0.5 + dx, project.height * 0.5 + dy)
            if rot != 0.0:
                canvas.rotate(rot)
            if scale != 1.0:
                canvas.scale(scale, scale)
            canvas.translate(-project.width * 0.5, -project.height * 0.5)

        for l in visible_layers:
            kf = _active_keyframe(l["frames"], f_num)
            if kf is None:
                continue
            fd = l["frames"][kf]
            ck = fd.get("src") or f"{l['id']}_{kf}"
            if ck not in image_cache and fd.get("bytes"):
                im = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(fd["bytes"]))
                if im is not None:
                    image_cache[ck] = im
            if ck in image_cache:
                px = int(fd.get("top_left_x", -project.width // 2)) + project.width * 0.5
                py = int(fd.get("top_left_y", -project.height // 2)) + project.height * 0.5
                op = float(fd.get("opacity", 1.0))
                paint = skia.Paint(Alphaf=op) if op < 0.999 else None
                canvas.drawImage(image_cache[ck], px, py, skia.SamplingOptions(skia.FilterMode.kLinear), paint)
        canvas.restore()

        arr = surf.toarray()
        pil_im = Image.fromarray(arr, "RGBA").convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        c, r = idx % cols, idx // cols
        x0, y0 = c * tw, r * th
        sheet.paste(pil_im, (x0, y0))
        draw.rectangle([x0 + 8, y0 + 8, x0 + 210, y0 + 38], fill=(24, 22, 20))
        draw.text((x0 + 16, y0 + 12), f"f={f_num}/{max_f}", font=font, fill=(248, 242, 228))

    os.makedirs(os.path.dirname(os.path.abspath(output_png)), exist_ok=True)
    sheet.save(output_png, format="PNG")
    return {"output_png": output_png, "sampled_frames": sample_frames, "size": f"{sheet.width}x{sheet.height}"}


def make_contact_sheet_from_mp4(mp4_path: str, output_png: str, count: int = 8, cols: int = 4) -> Dict[str, any]:
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    if not ffmpeg_bin or not ffprobe_bin:
        raise RuntimeError("ffmpeg/ffprobe required for MP4 contact sheet")

    probe = subprocess.run(
        [ffprobe_bin, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,nb_frames", "-of", "csv=p=0", mp4_path],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    parts = probe.stdout.strip().split(",")
    vw, vh, total_f = int(parts[0]), int(parts[1]), int(parts[2])
    sample_frames = [
        max(1, min(total_f, int(round(1 + i * (total_f - 1) / max(1, count - 1)))))
        for i in range(count)
    ]

    tw, th = 640, int(round(640 * vh / max(1, vw)))
    rows = (count + cols - 1) // cols
    sheet = Image.new("RGB", (tw * cols, th * rows), (28, 30, 36))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 20)
    except OSError:
        font = ImageFont.load_default()

    with tempfile.TemporaryDirectory() as td:
        expr = "+".join(f"eq(n\\,{f - 1})" for f in sample_frames)
        pat = os.path.join(td, "f_%02d.png")
        subprocess.run(
            [ffmpeg_bin, "-y", "-i", mp4_path, "-vf", f"select='{expr}'", "-vsync", "0", pat],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        for idx, f_num in enumerate(sample_frames):
            im = Image.open(os.path.join(td, f"f_{idx + 1:02d}.png")).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            c, r = idx % cols, idx // cols
            x0, y0 = c * tw, r * th
            sheet.paste(im, (x0, y0))
            draw.rectangle([x0 + 8, y0 + 8, x0 + 210, y0 + 38], fill=(24, 22, 20))
            draw.text((x0 + 16, y0 + 12), f"f={f_num}/{total_f}", font=font, fill=(248, 242, 228))

    os.makedirs(os.path.dirname(os.path.abspath(output_png)), exist_ok=True)
    sheet.save(output_png, format="PNG")
    return {"output_png": output_png, "sampled_frames": sample_frames, "size": f"{sheet.width}x{sheet.height}"}
