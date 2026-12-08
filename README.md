# studio-pencil2d-mcp

High-speed, **Skia-powered** Model Context Protocol (MCP) server for stylized 2D animation in **Pencil2D** — featuring pluggable daily **Style Packs**, canonical Bezier character rigs, real Camera Layer interpolation, and a zero-disk-temp raw FFmpeg video exporter.

---

## Measured Speedup (1920×1080 @ 24 fps, 288 frames, 120 keyframes)

| Stage | Pillow + `pencil2d-mcp` | `studio-pencil2d-mcp` (Skia) | Improvement |
| :--- | :---: | :---: | :---: |
| Render 120 keyframes (5 layers) | 418.7 s | **22.39 s** (6 workers) | **18.7× faster** |
| `.pclx` archive save & size | 82.7 MB | **0.12 s / 30.17 MB** | **2.7× smaller** |
| Export 288 frames to H.264 MP4 | 421.4 s | **64.97 s** (168/288 held) | **6.5× faster** |
| **Total end-to-end** | **840.1 s** | **87.48 s** | **9.6× faster** |

---

## Why It's Fast

1. **Native Skia vector/Bezier engine (`skia-python`)** — Draws anti-aliased cubic Beziers, variable-width tapered ribbons, soft Gaussian blushes, gradients, and clipped cel shadows in C++ at `1×` resolution (no 4× CPU supersampling buffers).
2. **Zero-disk-temp raw-pipe FFmpeg exporter** — Composites directly onto an `RGBA8888` Skia surface and streams raw bytes into `ffmpeg -f rawvideo -pix_fmt rgba -i -`.
3. **Held-frame caching** — Automatically reuses composited frame bytes on twos and still holds in `0 ms`.
4. **`ZIP_STORED` + SHA-256 deduplicated `.pclx`** — Stores already-compressed PNGs without redundant zlib deflation and shares identical frames across layers.
5. **Real Camera Layer execution** — Interpolates `Camera Layer` (`dx`, `dy`, `scale`, `rotation`) directly during export so pans/zooms only paint the background once.

---

## Installation

```bash
pip install -e .
```

*(Requires `ffmpeg` and `ffprobe` on `PATH` for MP4 export.)*

## Configure as an MCP Server

Add to your MCP config (e.g. `~/.gemini/config/mcp_config.json`, Claude Desktop, or Cursor):

```json
{
  "mcpServers": {
    "studio-pencil2d": {
      "command": "python",
      "args": ["-m", "studio_pencil2d_mcp", "serve"]
    }
  }
}
```

## MCP Tools (12)

- **Styles**: `list_styles`, `get_style_guide`
- **Project**: `create_project`, `inspect_project`, `validate_project`, `manage_palette`, `set_camera`, `add_frames_batch`
- **Rendering & QA**: `render_character_sheet`, `render_shot`, `preview_contact_sheet`, `export_video`

---

## Add a New Style Pack in 1 File

Drop a single `.py` file into `src/studio_pencil2d_mcp/styles/` (or any folder set in `STUDIO_PENCIL2D_STYLES_DIR`) exposing `STYLE = StylePack(...)`:

```python
from studio_pencil2d_mcp.styles import StylePack

STYLE = StylePack(
    name="ink_wash",
    title="Sumi-e Ink Wash",
    description="Warm rice-paper backdrop, charcoal ink, soft slate shadows.",
    sun_side="right",
    ink_brown=(42, 38, 36),
    skin_base=(246, 234, 218),
    # override any palette colors or custom render_background()
)
```

`list_styles` and `get_style_guide` discover it automatically with zero core code edits.

## License

MIT
