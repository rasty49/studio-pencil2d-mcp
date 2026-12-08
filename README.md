<p align="center">
  <img src="docs/assets/cover-banner.png" alt="studio-pencil2d-mcp — Skia-Powered Stylized 2D Animation MCP Server for Pencil2D" width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge" alt="MIT License" />
  <img src="https://img.shields.io/badge/MCP-12_Tools-6366F1?style=for-the-badge" alt="MCP 12 Tools" />
  <img src="https://img.shields.io/badge/Engine-Skia_C%2B%2B-F59E0B?style=for-the-badge" alt="Engine Skia C++" />
  <img src="https://img.shields.io/badge/Speedup-9.6x_Faster-14B8A6?style=for-the-badge" alt="9.6x Faster" />
</p>

<p align="center">
  <strong>studio-pencil2d-mcp</strong> is a high-speed, <strong>Skia-powered</strong> Model Context Protocol (MCP) server for stylized 2D anime &amp; hand-painted animation in <strong>Pencil2D</strong> — built with pluggable daily <strong>Style Packs</strong>, canonical Bezier character rigs, real Camera Layer interpolation, and a zero-disk-temp raw-pipe FFmpeg exporter.
</p>

<p align="center">
  <a href="#live-animated-output">Demo</a> ·
  <a href="#measured-benchmarks">Benchmarks</a> ·
  <a href="#pluggable-daily-style-packs">Style Packs</a> ·
  <a href="#character-consistency--scene-gallery">Scenes</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#installation--mcp-configuration">Quickstart</a> ·
  <a href="#mcp-tools-12">MCP Tools</a>
</p>

---

## Live Animated Output

<p align="center">
  <img src="docs/assets/demo-shot3.gif" alt="Animated Shot 3 output rendered by studio-pencil2d-mcp" width="760" />
</p>

<p align="center">
  <em>1920×1080 @ 24 fps animated close-up (3-drawing blink, gaze shift, eased head tilt, and wind-stirred hair strands) — rendered end-to-end by <code>studio-pencil2d-mcp</code> using <code>ghibli_morning</code> + <code>AnimeCharacterRig</code> in <strong>22.39 s</strong>. Reproduce with <code>python benchmarks/bench_shot3.py</code>.</em>
</p>

---

## Measured Benchmarks

All timings below were measured directly on **Shot 3** (`1920×1080 @ 24 fps`, `288` total frames / `12.0 s`, `120` unique keyframes across `5` layers, `6` CPU workers):

<p align="center">
  <img src="docs/assets/benchmark-chart.png" alt="Measured Benchmark Chart: Skia Engine vs Pillow Baseline" width="100%" />
</p>

| Stage | Pillow + `pencil2d-mcp` | `studio-pencil2d-mcp` (Skia) | Improvement |
| :--- | :---: | :---: | :---: |
| Render 120 keyframes (5 layers) | 418.7 s | **22.39 s** (6 workers) | **18.7× faster** |
| `.pclx` archive save & size | 82.7 MB | **0.12 s / 30.17 MB** | **2.7× smaller** |
| Export 288 frames to H.264 MP4 | 421.4 s | **64.97 s** (168/288 held) | **6.5× faster** |
| **Total end-to-end** | **840.1 s** | **87.48 s** | **9.6× faster** |

### Why It's Fast

1. **Native Skia vector/Bezier engine (`skia-python`)** — Draws anti-aliased cubic Beziers, tapered variable-width ink lines, soft Gaussian blushes, gradients, and clipped cel shadows in C++ at `1×` resolution (eliminating slow `4×` CPU supersampling buffers).
2. **Zero-disk-temp raw-pipe FFmpeg exporter** — Composites layers directly onto an `RGBA8888` Skia surface and streams raw bytes into `ffmpeg -f rawvideo -pix_fmt rgba -i -`.
3. **Held-frame caching** — Reuses encoded RGBA bytes across animation on twos and static holds in `0 ms` (`168/288` frames reused in Shot 3).
4. **`ZIP_STORED` + SHA-256 deduplicated `.pclx`** — Packs already-compressed PNG assets without redundant zlib recompression and shares identical frames across layers.
5. **Real Camera Layer execution** — Interpolates `Camera Layer` (`dx`, `dy`, `scale`, `rotation`) directly during export so pans and zooms only paint the background once.

---

## Pluggable Daily Style Packs

<p align="center">
  <img src="docs/assets/style-packs.png" alt="Side-by-side comparison of ghibli_morning and ghibli_golden style packs" width="100%" />
</p>

Every style lives in a single self-contained Python module inside [`src/studio_pencil2d_mcp/styles/`](src/studio_pencil2d_mcp/styles/) (or any directory pointed to by `STUDIO_PENCIL2D_STYLES_DIR`). Drop in a file exposing `STYLE = StylePack(...)`, and `list_styles` / `get_style_guide` auto-discover it immediately with zero core edits:

```python
from studio_pencil2d_mcp.styles import StylePack

STYLE = StylePack(
    name="ink_wash",
    title="Sumi-e Ink Wash",
    description="Warm rice-paper backdrop, charcoal ink, soft slate shadows.",
    sun_side="right",
    ink_brown=(42, 38, 36),
    skin_base=(246, 234, 218),
    # override any palette swatch, lighting rule, or custom render_background()
)
```

---

## Character Consistency & Scene Gallery

### Canonical Bezier Character Rig
Consistent eye geometry, face proportions, two-tone cel shadows, and warm rim highlights across head turns, expressions, and style packs:

<p align="center">
  <img src="docs/assets/character-sheet.png" alt="Canonical Bezier Character Rig sheet across views and expressions" width="100%" />
</p>

### 6-Shot Storyboard Scenes
Multi-shot visual continuity from *"The First Drop"* — wide establishing shot under giant leaf, medium light-cross, close-up wind & blink, extreme close-up eye drop reflection, nose-drop surprise beat, and pull-back finale:

<p align="center">
  <img src="docs/assets/scene-gallery.png" alt="6-Shot Storyboard Scene Gallery at 1920x1080" width="100%" />
</p>

### Automated Visual QA (`preview_contact_sheet`)
Inspect pacing, eye tracking, and temporal consistency across exported `.pclx` projects or `.mp4` renders in one call:

<p align="center">
  <img src="docs/assets/contact-sheet.png" alt="Automated 8-frame QA contact sheet generated from MP4" width="100%" />
</p>

---

## Architecture

```mermaid
flowchart LR
    Agent["MCP Client<br/>(Antigravity / Claude / Cursor)"] -->|"JSON-RPC stdio"| Server["studio-pencil2d-mcp<br/>(12 Tools)"]
    Styles["Daily Style Packs<br/>(ghibli_morning, ghibli_golden, ...)"] -->|"Auto-Discovered"| Server
    Rig["Canonical AnimeCharacterRig<br/>(Bezier + Tapering + Cel Shadows)"] -->|"Cropped 5-Layer PNGs"| Server
    Server -->|"1x Anti-Aliased C++ Skia"| PCLX[".pclx Project<br/>(ZIP_STORED + SHA-256 Dedup)"]
    PCLX -->|"Camera Pan/Zoom +<br/>Held-Frame Cache"| Exporter["Raw RGBA8888 Pipe<br/>→ FFmpeg H.264 MP4"]
    Exporter -->|"QA Contact Sheet"| Agent
```

---

## Installation & MCP Configuration

### 1. Install
Requires **Python 3.10+** and `ffmpeg` / `ffprobe` on `PATH` for MP4 export:

```bash
git clone https://github.com/rasty49/studio-pencil2d-mcp.git
cd studio-pencil2d-mcp
pip install -e .
```

### 2. Configure Your MCP Client
Add to `~/.gemini/config/mcp_config.json`, Claude Desktop, or Cursor:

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

### 3. Reproduce the Benchmark or Regenerate Showcase Assets
```bash
python benchmarks/bench_shot3.py
python scripts/generate_readme_assets.py
```

---

## MCP Tools (12)

| Category | Tool | Purpose |
| :--- | :--- | :--- |
| **Styles** | `list_styles` | Auto-discover registered Style Packs (`styles/` + `STUDIO_PENCIL2D_STYLES_DIR`) |
| **Styles** | `get_style_guide` | Return craft rules, sun direction, and full palette swatches for a style |
| **Project** | `create_project` | Initialize a multi-layer `.pclx` project with custom FPS and canvas size |
| **Project** | `inspect_project` | Inspect layer structure, keyframe indices, palette size, and camera tracks |
| **Project** | `validate_project` | Verify XML integrity and frame image references inside `.pclx` |
| **Project** | `manage_palette` | Add or update RGBA swatches in the Pencil2D project palette |
| **Project** | `set_camera` | Add or update `Camera Layer` keyframes (`dx`, `dy`, `scale`, `rotation`) |
| **Project** | `add_frames_batch` | Batch-import PNG frames from disk or base64 with `top_left_x` / `top_left_y` |
| **Render & QA** | `render_character_sheet` | Render a model sheet (`Front`, `3/4`, `Calm`, `Surprised`, `Laughing`) |
| **Render & QA** | `render_shot` | Render an animated 5-layer close-up/medium shot directly to `.pclx` & `.mp4` |
| **Render & QA** | `preview_contact_sheet` | Build a visual QA contact-sheet PNG from any `.pclx` or `.mp4` |
| **Render & QA** | `export_video` | Composite layers + camera interpolation into H.264 MP4 via raw FFmpeg pipe |

---

<p align="center">
  <img src="docs/assets/logo.svg" alt="studio-pencil2d-mcp logo" width="48" />
</p>

## License

Released under the [MIT License](LICENSE).
