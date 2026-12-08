"""
Model Context Protocol (MCP) JSON-RPC 2.0 stdio server for studio-pencil2d-mcp.
"""

import base64
import json
import math
import os
import sys
import traceback
from typing import Any, Dict, List

import skia

from . import __version__
from .engine.contact_sheet import make_contact_sheet_from_mp4, make_contact_sheet_from_pclx
from .engine.exporter import export_video
from .engine.pclx import Pencil2DProject
from .engine.skia_canvas import make_surface, surface_crop_and_encode, surface_to_png_bytes
from .rigs.anime_character import AnimeCharacterRig
from .styles import get_style, list_styles

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "list_styles",
        "description": "List all auto-discovered style packs available for stylized 2D animation.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_style_guide",
        "description": "Retrieve craft guidelines, palette swatches, and lighting rules for a style pack.",
        "inputSchema": {
            "type": "object",
            "properties": {"style": {"type": "string", "description": "Style pack name (e.g. 'ghibli_morning')."}},
            "required": ["style"],
        },
    },
    {
        "name": "create_project",
        "description": "Create a new multi-layer Pencil2D (.pclx) project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "width": {"type": "integer", "default": 1920},
                "height": {"type": "integer", "default": 1080},
                "fps": {"type": "integer", "default": 24},
                "layer_names": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["project_path"],
        },
    },
    {
        "name": "inspect_project",
        "description": "Inspect layers, keyframes, palette count, and camera settings of a .pclx file.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_path": {"type": "string"}},
            "required": ["project_path"],
        },
    },
    {
        "name": "validate_project",
        "description": "Validate XML integrity and frame image assets in a .pclx project.",
        "inputSchema": {
            "type": "object",
            "properties": {"project_path": {"type": "string"}},
            "required": ["project_path"],
        },
    },
    {
        "name": "manage_palette",
        "description": "Add or update a color swatch in a .pclx project palette.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "color_name": {"type": "string"},
                "red": {"type": "integer"},
                "green": {"type": "integer"},
                "blue": {"type": "integer"},
                "alpha": {"type": "integer", "default": 255},
            },
            "required": ["project_path", "color_name", "red", "green", "blue"],
        },
    },
    {
        "name": "set_camera",
        "description": "Add/update a Camera Layer keyframe (dx, dy, scale, rotation). Interpolated between keys on export.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "frame": {"type": "integer", "default": 1},
                "dx": {"type": "number", "default": 0.0},
                "dy": {"type": "number", "default": 0.0},
                "scale": {"type": "number", "default": 1.0},
                "rotation": {"type": "number", "default": 0.0},
            },
            "required": ["project_path"],
        },
    },
    {
        "name": "add_frames_batch",
        "description": "Batch-import PNG frames (with auto-dedup & ZIP_STORED) into a .pclx project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "layer_name": {"type": "string"},
                "frames": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "frame": {"type": "integer"},
                            "layer": {"type": "string"},
                            "image_path": {"type": "string"},
                            "base64_data": {"type": "string"},
                            "top_left_x": {"type": "integer"},
                            "top_left_y": {"type": "integer"},
                        },
                        "required": ["frame"],
                    },
                },
            },
            "required": ["project_path", "frames"],
        },
    },
    {
        "name": "render_character_sheet",
        "description": "Render a Skia character model sheet (Front, 3/4, Calm, Surprised, Laughing) in any registered style.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "output_png": {"type": "string"},
                "style": {"type": "string", "default": "ghibli_morning"},
                "width": {"type": "integer", "default": 1920},
                "height": {"type": "integer", "default": 1080},
            },
            "required": ["output_png"],
        },
    },
    {
        "name": "render_shot",
        "description": "Render an animated 5-layer close-up/medium shot using Skia into a .pclx (and optional .mp4).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "output_mp4": {"type": "string"},
                "style": {"type": "string", "default": "ghibli_morning"},
                "frame_count": {"type": "integer", "default": 120},
                "fps": {"type": "integer", "default": 24},
                "width": {"type": "integer", "default": 1920},
                "height": {"type": "integer", "default": 1080},
                "on_twos": {"type": "boolean", "default": True},
            },
            "required": ["project_path"],
        },
    },
    {
        "name": "preview_contact_sheet",
        "description": "Render a visual inspection contact sheet PNG from a .pclx project or .mp4 video.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source_path": {"type": "string"},
                "output_png": {"type": "string"},
                "count": {"type": "integer", "default": 8},
                "cols": {"type": "integer", "default": 4},
            },
            "required": ["source_path", "output_png"],
        },
    },
    {
        "name": "export_video",
        "description": "Export a .pclx project to H.264 MP4 using Skia compositing, camera interpolation, held-frame cache, and raw FFmpeg pipe.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "output_path": {"type": "string"},
                "start_frame": {"type": "integer", "default": 1},
                "end_frame": {"type": "integer"},
                "fps": {"type": "integer"},
                "width": {"type": "integer"},
                "height": {"type": "integer"},
                "crf": {"type": "integer", "default": 18},
            },
            "required": ["project_path", "output_path"],
        },
    },
]


def render_character_sheet_png(output_png: str, style_name: str = "ghibli_morning", w: int = 1920, h: int = 1080) -> Dict[str, Any]:
    style = get_style(style_name)
    rig = AnimeCharacterRig(style)
    surf = make_surface(w, h)
    c = surf.getCanvas()

    bg = style.render_background(w, h, blur_sigma=12.0, include_ground=False)
    c.drawImage(bg.makeImageSnapshot(), 0, 0)

    panels = [
        ("Front", w * 0.16, h * 0.48, 125.0, 0.0, "calm", True),
        ("3/4", w * 0.42, h * 0.48, 125.0, 0.40, "calm", True),
        ("Calm", w * 0.72, h * 0.28, 95.0, 0.14, "calm", False),
        ("Surprised", w * 0.88, h * 0.28, 95.0, 0.14, "surprised", False),
        ("Laughing", w * 0.80, h * 0.70, 105.0, 0.14, "laughing", False),
    ]
    for _, px, py, hr, yaw, expr, inc_b in panels:
        layers = rig.render_layers(
            size=(w, h), head_center=(px, py), head_r=hr,
            yaw=yaw, expression=expr, include_body=inc_b,
        )
        for k in ("body", "face", "hair", "light_effects"):
            c.drawImage(layers[k].makeImageSnapshot(), 0, 0)

    os.makedirs(os.path.dirname(os.path.abspath(output_png)), exist_ok=True)
    with open(output_png, "wb") as f:
        f.write(surface_to_png_bytes(surf))
    return {"status": "success", "output_png": output_png, "style": style_name, "size": f"{w}x{h}"}


def render_animated_shot(
    project_path: str,
    style_name: str = "ghibli_morning",
    frame_count: int = 288,
    fps: int = 24,
    w: int = 1920,
    h: int = 1080,
    on_twos: bool = True,
    output_mp4: str = "",
) -> Dict[str, Any]:
    style = get_style(style_name)
    rig = AnimeCharacterRig(style)
    proj = Pencil2DProject.create(
        file_path=None, width=w, height=h, fps=fps,
        layer_names=["light_effects", "hair", "face", "body", "background"],
    )
    for cname, (r, g, b) in style.palette_swatches().items():
        proj.manage_palette(cname, r, g, b)

    # Static bokeh background (1 keyframe held across all frames)
    bg_surf = style.render_background(w, h, sun_amount=1.0, zoom=1.6, pan_y=0.05, blur_sigma=14.0, include_ground=False)
    proj.add_frame_bytes("background", 1, surface_to_png_bytes(bg_surf))

    step = 2 if on_twos else 1
    key_frames = list(range(1, frame_count + 1, step))

    for f_num in key_frames:
        t_sec = (f_num - 1) / float(fps)
        # Smooth ease in-out look-up + 3-drawing blinks + gentle breeze
        p_look = 0.0 if f_num < 60 else (1.0 if f_num > 180 else ((f_num - 60) / 120.0))
        p_look = p_look * p_look * (3.0 - 2.0 * p_look)
        blink = 0.0
        for bc in (55, 225):
            if abs(f_num - bc) <= 1:
                blink = 1.0
            elif abs(f_num - bc) <= 3:
                blink = max(blink, 0.5)

        cropped = rig.render_layers_cropped(
            size=(w, h),
            head_center=(w * 0.50, h * 0.51),
            head_r=315.0 * (h / 1080.0),
            yaw=0.16,
            tilt_deg=5.0 * p_look,
            expression="calm",
            blink=blink,
            gaze=(0.10 + 0.08 * p_look, -0.04 - 0.42 * p_look),
            wind_phase=t_sec * 2.2,
            wind_strength=0.45 + 0.40 * p_look,
            breath=t_sec * 1.5,
            sun_amount=1.0,
            include_body=True,
            body_mode="bust",
        )
        for lname in ("body", "face", "hair"):
            surf, tlx, tly = cropped[lname]
            proj.add_frame_bytes(lname, f_num, surface_to_png_bytes(surf), top_left_x=tlx, top_left_y=tly)

        light_surf = style.render_light_effects(w, h, sun_amount=1.0, shafts=0.52, motes_phase=t_sec * 1.1)
        char_le, le_tlx, le_tly = cropped["light_effects"]
        light_surf.getCanvas().drawImage(char_le.makeImageSnapshot(), le_tlx + w * 0.5, le_tly + h * 0.5)
        proj.add_frame_bytes("light_effects", f_num, surface_to_png_bytes(light_surf), top_left_x=-w // 2, top_left_y=-h // 2)

    proj.save(project_path, deduplicate=True)
    result: Dict[str, Any] = {
        "status": "success",
        "project_path": project_path,
        "style": style_name,
        "keyframes_rendered": len(key_frames),
        "total_frames": frame_count,
    }
    if output_mp4:
        exp = export_video(proj, output_mp4, start_frame=1, end_frame=frame_count, fps=fps, width=w, height=h)
        result["export"] = exp
    return result


def handle_tool(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    if name == "list_styles":
        return {"styles": list_styles()}

    if name == "get_style_guide":
        sp = get_style(args["style"])
        return {
            "name": sp.name,
            "title": sp.title,
            "description": sp.description,
            "sun_side": sp.sun_side,
            "guide_notes": sp.guide_notes,
            "palette": sp.palette_swatches(),
        }

    if name == "create_project":
        proj = Pencil2DProject.create(
            file_path=args["project_path"],
            width=args.get("width", 1920),
            height=args.get("height", 1080),
            fps=args.get("fps", 24),
            layer_names=args.get("layer_names"),
        )
        return {"status": "success", "summary": proj.inspect_summary()}

    if name == "inspect_project":
        return Pencil2DProject.load(args["project_path"]).inspect_summary()

    if name == "validate_project":
        return Pencil2DProject.load(args["project_path"]).validate()

    if name == "manage_palette":
        proj = Pencil2DProject.load(args["project_path"])
        proj.manage_palette(args["color_name"], args["red"], args["green"], args["blue"], args.get("alpha", 255))
        proj.save(args["project_path"])
        return {"status": "success", "palette_count": len(proj.palette)}

    if name == "set_camera":
        proj = Pencil2DProject.load(args["project_path"])
        proj.set_camera(
            args.get("frame", 1),
            args.get("dx", 0.0),
            args.get("dy", 0.0),
            args.get("scale", 1.0),
            args.get("rotation", 0.0),
        )
        proj.save(args["project_path"])
        return {"status": "success"}

    if name == "add_frames_batch":
        proj = Pencil2DProject.load(args["project_path"])
        default_layer = args.get("layer_name") or "Bitmap Layer"
        count = 0
        for item in args["frames"]:
            lname = item.get("layer") or default_layer
            if item.get("base64_data"):
                raw = base64.b64decode(item["base64_data"])
            elif item.get("image_path") and os.path.exists(item["image_path"]):
                with open(item["image_path"], "rb") as f:
                    raw = f.read()
            else:
                continue
            proj.add_frame_bytes(lname, item["frame"], raw, item.get("top_left_x"), item.get("top_left_y"))
            count += 1
        proj.save(args["project_path"])
        return {"status": "success", "frames_added": count, "summary": proj.inspect_summary()}

    if name == "render_character_sheet":
        return render_character_sheet_png(
            args["output_png"], args.get("style", "ghibli_morning"),
            args.get("width", 1920), args.get("height", 1080),
        )

    if name == "render_shot":
        return render_animated_shot(
            project_path=args["project_path"],
            style_name=args.get("style", "ghibli_morning"),
            frame_count=args.get("frame_count", 120),
            fps=args.get("fps", 24),
            w=args.get("width", 1920),
            h=args.get("height", 1080),
            on_twos=args.get("on_twos", True),
            output_mp4=args.get("output_mp4", ""),
        )

    if name == "preview_contact_sheet":
        src = args["source_path"]
        if src.lower().endswith(".pclx"):
            proj = Pencil2DProject.load(src)
            return make_contact_sheet_from_pclx(proj, args["output_png"], args.get("count", 8), args.get("cols", 4))
        return make_contact_sheet_from_mp4(src, args["output_png"], args.get("count", 8), args.get("cols", 4))

    if name == "export_video":
        proj = Pencil2DProject.load(args["project_path"])
        return export_video(
            proj,
            args["output_path"],
            start_frame=args.get("start_frame", 1),
            end_frame=args.get("end_frame"),
            fps=args.get("fps"),
            width=args.get("width"),
            height=args.get("height"),
            crf=args.get("crf", 18),
        )

    raise ValueError(f"Unknown tool: {name}")


def _send(obj: Dict[str, Any]):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def run_server():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue

        rid = req.get("id")
        method = req.get("method")
        params = req.get("params", {})

        if method == "initialize":
            _send({
                "jsonrpc": "2.0", "id": rid,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "studio-pencil2d-mcp", "version": __version__},
                },
            })
        elif method == "notifications/initialized":
            pass
        elif method == "ping":
            _send({"jsonrpc": "2.0", "id": rid, "result": {}})
        elif method == "tools/list":
            _send({"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            try:
                res = handle_tool(params.get("name", ""), params.get("arguments", {}))
                _send({"jsonrpc": "2.0", "id": rid,
                       "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]}})
            except Exception as e:
                _send({"jsonrpc": "2.0", "id": rid,
                       "result": {"content": [{"type": "text", "text": json.dumps({"error": f"{e}\n{traceback.format_exc()}"})}],
                                  "isError": True}})
        elif rid is not None:
            _send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"Method not found: {method}"}})
