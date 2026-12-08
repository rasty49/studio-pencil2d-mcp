"""
Head-to-head benchmark: studio-pencil2d-mcp (Skia + ZIP_STORED dedup + raw-pipe FFmpeg)
vs baseline Pillow + pencil2d-mcp (840.1s) on Shot 3 (1920x1080, 24fps, 288 frames, 120 keyframes).
Also generates a 2-style comparison image (ghibli_morning vs ghibli_golden).
"""

import concurrent.futures
import os
import time
from typing import Dict, List, Tuple
import skia

from studio_pencil2d_mcp.engine.contact_sheet import make_contact_sheet_from_mp4
from studio_pencil2d_mcp.engine.exporter import export_video
from studio_pencil2d_mcp.engine.pclx import Pencil2DProject
from studio_pencil2d_mcp.engine.skia_canvas import make_surface, surface_to_png_bytes
from studio_pencil2d_mcp.rigs.anime_character import AnimeCharacterRig
from studio_pencil2d_mcp.styles import get_style

BENCH_DIR = os.path.dirname(os.path.abspath(__file__))
PCLX_PATH = os.path.join(BENCH_DIR, "bench_shot3.pclx")
MP4_PATH = os.path.join(BENCH_DIR, "bench_shot3.mp4")
CHECK_PNG = os.path.join(BENCH_DIR, "bench_shot3_check.png")
STYLE_CMP_PNG = os.path.join(BENCH_DIR, "style_comparison.png")

W, H, FPS, TOTAL_FRAMES = 1920, 1080, 24, 288


def _render_worker(f_num: int) -> Tuple[int, Dict[str, Tuple[bytes, int, int]]]:
    style = get_style("ghibli_morning")
    rig = AnimeCharacterRig(style)
    t_sec = (f_num - 1) / float(FPS)
    p_look = 0.0 if f_num <= 85 else (1.0 if f_num >= 181 else (f_num - 85) / 96.0)
    p_look = p_look * p_look * (3.0 - 2.0 * p_look)
    blink = 0.0
    for bc in (67, 229):
        if abs(f_num - bc) <= 1:
            blink = 1.0
        elif abs(f_num - bc) <= 3:
            blink = max(blink, 0.5)

    cropped = rig.render_layers_cropped(
        size=(W, H), head_center=(W * 0.50, H * 0.51), head_r=315.0,
        yaw=0.16, tilt_deg=5.0 * p_look, expression="calm", blink=blink,
        gaze=(0.10 + 0.08 * p_look, -0.04 - 0.42 * p_look),
        wind_phase=t_sec * 2.2, wind_strength=0.40 + 0.50 * p_look,
        breath=t_sec * 1.5, sun_amount=1.0, include_body=True, body_mode="bust",
    )
    out: Dict[str, Tuple[bytes, int, int]] = {}
    for lname in ("body", "face", "hair"):
        surf, tlx, tly = cropped[lname]
        out[lname] = (surface_to_png_bytes(surf), tlx, tly)

    # Light effects: Mira's rim bloom + drifting dust motes (cropped tightly; static sunbeams baked into bg)
    char_le, le_tlx, le_tly = cropped["light_effects"]
    out["light_effects"] = (surface_to_png_bytes(char_le), le_tlx, le_tly)
    return f_num, out


def render_style_comparison():
    """Render side-by-side comparison of ghibli_morning vs ghibli_golden on the same rig."""
    surf = make_surface(W, H)
    c = surf.getCanvas()
    half_w = W // 2
    for idx, sname in enumerate(("ghibli_morning", "ghibli_golden")):
        sp = get_style(sname)
        rig = AnimeCharacterRig(sp)
        bg = sp.render_background(half_w, H, sun_amount=1.0, zoom=1.4, blur_sigma=12.0, include_ground=False)
        layers = rig.render_layers(
            size=(half_w, H), head_center=(half_w * 0.50, H * 0.52), head_r=260.0,
            yaw=0.22, expression="gentle_smile", wind_phase=0.8, wind_strength=0.55,
        )
        light = sp.render_light_effects(half_w, H, sun_amount=1.0, shafts=0.65)
        x_off = idx * half_w
        c.drawImage(bg.makeImageSnapshot(), x_off, 0)
        for k in ("body", "face", "hair", "light_effects"):
            c.drawImage(layers[k].makeImageSnapshot(), x_off, 0)
        c.drawImage(light.makeImageSnapshot(), x_off, 0)

    c.drawLine(half_w, 0, half_w, H, skia.Paint(Color=skia.Color(40, 32, 28, 255), StrokeWidth=4))
    with open(STYLE_CMP_PNG, "wb") as f:
        f.write(surface_to_png_bytes(surf))
    print("Saved style comparison:", STYLE_CMP_PNG)


def main():
    style = get_style("ghibli_morning")
    t_start = time.perf_counter()

    # 1. Parallel Skia rendering (120 keyframes across 288 frames on twos)
    t_ren0 = time.perf_counter()
    proj = Pencil2DProject.create(
        file_path=None, width=W, height=H, fps=FPS,
        layer_names=["light_effects", "hair", "face", "body", "background"],
    )
    for cname, (r, g, b) in style.palette_swatches().items():
        proj.manage_palette(cname, r, g, b)

    bg_surf = style.render_background(W, H, sun_amount=1.0, zoom=1.6, pan_y=0.05, blur_sigma=14.0, include_ground=False)
    shafts_surf = style.render_light_effects(W, H, sun_amount=1.0, shafts=0.52, motes_phase=0.0)
    bg_surf.getCanvas().drawImage(shafts_surf.makeImageSnapshot(), 0, 0)
    proj.add_frame_bytes("background", 1, surface_to_png_bytes(bg_surf))

    key_frames = list(range(1, 36, 4)) + list(range(37, 254, 2)) + [265, 277]
    assert len(key_frames) == 120

    workers = min(6, os.cpu_count() or 4)
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        for f_num, layer_map in ex.map(_render_worker, key_frames):
            for lname, (b_png, tlx, tly) in layer_map.items():
                proj.add_frame_bytes(lname, f_num, b_png, top_left_x=tlx, top_left_y=tly)

    t_ren1 = time.perf_counter()

    # 2. Save .pclx (ZIP_STORED + SHA-256 deduplication)
    t_pclx0 = time.perf_counter()
    proj.save(PCLX_PATH, deduplicate=True)
    t_pclx1 = time.perf_counter()
    pclx_mb = os.path.getsize(PCLX_PATH) / (1024.0 * 1024.0)

    # 3. Export MP4 via raw-pipe FFmpeg + held-frame cache
    t_exp0 = time.perf_counter()
    exp_res = export_video(proj, MP4_PATH, start_frame=1, end_frame=TOTAL_FRAMES, fps=FPS, width=W, height=H)
    t_exp1 = time.perf_counter()
    total_s = t_exp1 - t_start

    print("\n=== BENCHMARK RESULTS (Shot 3: 1920x1080, 24fps, 288 frames, 120 keyframes) ===")
    print(f"Render 120x4 layers (Skia 1x, {workers}w): {t_ren1 - t_ren0:.2f}s  (vs Pillow 418.7s)")
    print(f"Save .pclx (ZIP_STORED+dedup):       {t_pclx1 - t_pclx0:.2f}s  size={pclx_mb:.2f} MB (vs 82.7 MB)")
    print(f"Export MP4 (raw FFmpeg pipe):        {t_exp1 - t_exp0:.2f}s  (held reused={exp_res['held_frames_reused']}/288)")
    print(f"TOTAL END-TO-END TIME:               {total_s:.2f}s  (vs 840.1s -> {840.1 / total_s:.1f}x faster!)")

    make_contact_sheet_from_mp4(MP4_PATH, CHECK_PNG, count=8, cols=4)
    render_style_comparison()


if __name__ == "__main__":
    main()
