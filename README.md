<p align="center">
  <img src="docs/assets/cover-banner.png" alt="studio-pencil2d-mcp" width="100%" />
</p>

# studio-pencil2d-mcp

An MCP server that lets an AI assistant (Claude, Codex, Antigravity, Cursor, and others) create and edit [Pencil2D](https://www.pencil2d.org/) animation projects.

The assistant can create `.pclx` projects, add layers, frames, palette colours and camera moves, render a rigged character in a chosen style, export the result to MP4, and build contact sheets so it can check its own output. Drawing uses [Skia](https://skia.org/) through `skia-python`, and the `.pclx` files open normally in Pencil2D 0.7.x, so you can keep working on them by hand.

<p align="center">
  <img src="docs/assets/demo-shot3.gif" alt="Animated close-up rendered by the server" width="720" />
  <br/>
  <em>A 12-second, 1920×1080 close-up (blink, gaze shift, head tilt, wind in the hair) rendered with the <code>ghibli_morning</code> style. Reproduce it with <code>python benchmarks/bench_shot3.py</code>.</em>
</p>

## Contents

- [Requirements](#requirements)
- [Install](#install)
- [Connect it to your client](#connect-it-to-your-client)
- [Tools](#tools)
- [Example prompts](#example-prompts)
- [Command-line use](#command-line-use)
- [Style packs](#style-packs)
- [How it works](#how-it-works)
- [Performance](#performance)
- [Troubleshooting](#troubleshooting)

## Requirements

- Python 3.10 or newer
- `ffmpeg` and `ffprobe` on your `PATH`. You need them for MP4 export and for contact sheets made from MP4 files. Everything else works without them.
- Pencil2D 0.7.x, if you want to open the projects (optional)

## Install

```bash
git clone https://github.com/rasty49/studio-pencil2d-mcp.git
cd studio-pencil2d-mcp
python -m venv .venv
```

Activate the environment and install:

```bash
# macOS / Linux
source .venv/bin/activate
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

pip install -e .
```

This installs a `studio-pencil2d-mcp` command into the virtual environment. Check that it works:

```bash
studio-pencil2d-mcp styles
```

### Find the full path to the command

Desktop apps (Claude Desktop, Antigravity, Cursor) don't see your activated virtual environment, so point them at the full path of the command:

| OS | Path |
| :--- | :--- |
| Windows | `C:\path\to\studio-pencil2d-mcp\.venv\Scripts\studio-pencil2d-mcp.exe` |
| macOS / Linux | `/path/to/studio-pencil2d-mcp/.venv/bin/studio-pencil2d-mcp` |

The examples below use `/ABSOLUTE/PATH/TO/studio-pencil2d-mcp` as a placeholder for that path. On Windows, write backslashes in JSON as `\\` or use forward slashes.

## Connect it to your client

The server talks MCP over stdio and takes one argument: `serve`. Every client needs the same two things: the command and `["serve"]`.

### Claude Code

```bash
claude mcp add studio-pencil2d -- /ABSOLUTE/PATH/TO/studio-pencil2d-mcp serve
```

Add `--scope user` to make it available in every project. Run `claude mcp list` to check it connected.

### Claude Desktop

Open **Settings → Developer → Edit Config**, or edit the file directly:

- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "studio-pencil2d": {
      "command": "/ABSOLUTE/PATH/TO/studio-pencil2d-mcp",
      "args": ["serve"]
    }
  }
}
```

Restart Claude Desktop completely (quit it from the tray or menu bar, not just the window).

### OpenAI Codex (CLI and IDE extension)

```bash
codex mcp add studio-pencil2d -- /ABSOLUTE/PATH/TO/studio-pencil2d-mcp serve
```

Or add it to `~/.codex/config.toml`:

```toml
[mcp_servers.studio-pencil2d]
command = "/ABSOLUTE/PATH/TO/studio-pencil2d-mcp"
args = ["serve"]
startup_timeout_sec = 30
```

The first start imports Skia, which can take a few seconds. The longer timeout keeps Codex from giving up too early.

### Google Antigravity

In the Agent panel, open the **⋯** menu → **MCP Servers** → **Manage MCP Servers** → **View raw config**. This opens `mcp_config.json` (usually `~/.gemini/antigravity/mcp_config.json`). Add:

```json
{
  "mcpServers": {
    "studio-pencil2d": {
      "command": "/ABSOLUTE/PATH/TO/studio-pencil2d-mcp",
      "args": ["serve"]
    }
  }
}
```

Save the file, then click **Refresh** in the MCP Servers panel.

### Gemini CLI

Add the same `mcpServers` block to `~/.gemini/settings.json` (all projects) or to `.gemini/settings.json` (one project).

### Cursor

Add the same `mcpServers` block to `~/.cursor/mcp.json` (all projects) or to `.cursor/mcp.json` in a project.

### VS Code (Copilot agent mode)

Create `.vscode/mcp.json`. Note that VS Code uses `servers`, not `mcpServers`:

```json
{
  "servers": {
    "studio-pencil2d": {
      "type": "stdio",
      "command": "/ABSOLUTE/PATH/TO/studio-pencil2d-mcp",
      "args": ["serve"]
    }
  }
}
```

### Windsurf

Add the same `mcpServers` block to `~/.codeium/windsurf/mcp_config.json`.

### Other clients

Any MCP client that can launch a stdio server will work. Use `/ABSOLUTE/PATH/TO/studio-pencil2d-mcp serve` as the command. If the client can only run `python`, use `/path/to/.venv/bin/python -m studio_pencil2d_mcp serve` instead.

### Optional environment variable

| Variable | Purpose |
| :--- | :--- |
| `STUDIO_PENCIL2D_STYLES_DIR` | Extra folder to load style packs from (see [Style packs](#style-packs)). |

In JSON configs, set it with an `"env": { "STUDIO_PENCIL2D_STYLES_DIR": "/path/to/styles" }` entry next to `args`.

## Tools

Give tools **absolute file paths**. Relative paths resolve against the server's working directory, which is different in every client.

**Styles**

| Tool | What it does |
| :--- | :--- |
| `list_styles` | Lists the available style packs. |
| `get_style_guide` | Returns a style's palette, light direction and drawing notes. |

**Projects**

| Tool | What it does |
| :--- | :--- |
| `create_project` | Creates an empty `.pclx` with the canvas size, frame rate and layers you choose. |
| `inspect_project` | Lists the layers, keyframes, palette size and camera keys. |
| `validate_project` | Checks the project XML and confirms that every referenced frame image exists. |
| `manage_palette` | Adds or updates a named RGBA colour in the project palette. |
| `set_camera` | Sets a camera keyframe (`dx`, `dy`, `scale`, `rotation`). Values between keys are interpolated on export. |
| `add_frames_batch` | Adds PNG frames to layers, from file paths or base64 data, with optional placement offsets. |

**Rendering and checking**

| Tool | What it does |
| :--- | :--- |
| `render_character_sheet` | Renders a model sheet of the built-in character (front, 3/4, calm, surprised, laughing) to PNG. |
| `render_shot` | Renders an animated close-up of the character into a new 5-layer `.pclx`, and to MP4 if you give `output_mp4`. |
| `export_video` | Exports a `.pclx` to H.264 MP4, applying camera moves. You can set the frame range, size, fps and CRF. |
| `preview_contact_sheet` | Builds a grid of sampled frames from a `.pclx` or `.mp4`, so the assistant can review its output. |

## Example prompts

Once the server is connected, you can ask your assistant things like:

- "List the available styles and show me the style guide for `ghibli_golden`."
- "Render a character sheet in `ghibli_morning` to `C:/anim/sheet.png`."
- "Render a 5-second shot at 24 fps to `C:/anim/shot1.pclx` and `C:/anim/shot1.mp4`, then make a contact sheet so we can check the blink timing."
- "Create a 1280×720 project at `~/anim/walk.pclx` with layers `bg`, `char` and `fx`, then import the PNGs in `~/anim/frames/` onto `char`."
- "Add a slow push-in: camera scale 1.0 at frame 1, 1.15 at frame 96. Then export to MP4."

## Command-line use

The same package works without an MCP client:

```bash
studio-pencil2d-mcp styles                              # list style packs
studio-pencil2d-mcp inspect shot.pclx                   # print a project summary
studio-pencil2d-mcp export shot.pclx -o shot.mp4        # export to MP4
studio-pencil2d-mcp preview shot.mp4 -o sheet.png       # contact sheet (8 frames by default)
```

## Style packs

<p align="center">
  <img src="docs/assets/style-packs.png" alt="ghibli_morning and ghibli_golden side by side" width="100%" />
</p>

Two styles are included:

- `ghibli_morning`: early morning after rain, low sun from the right, cool blue-green shadows, warm brown line work.
- `ghibli_golden`: a warm golden-hour palette.

Each style is a single Python file that defines a `StylePack`. To add one, create a file in `src/studio_pencil2d_mcp/styles/` or in the folder set by `STUDIO_PENCIL2D_STYLES_DIR`. The server finds it automatically:

```python
# ink_wash.py
from studio_pencil2d_mcp.styles import StylePack

STYLE = StylePack(
    name="ink_wash",
    title="Ink Wash",
    description="Rice-paper background, charcoal ink, soft slate shadows.",
    sun_side="left",
    ink_brown=(42, 38, 36),
    skin_base=(246, 234, 218),
    guide_notes=["Keep lines dry and broken; avoid saturated colour."],
)
```

See the `StylePack` dataclass in [`styles/__init__.py`](src/studio_pencil2d_mcp/styles/__init__.py) for every field you can override, including a custom `render_background()`.

<details>
<summary>Character sheet, storyboard frames and contact sheet</summary>

<p align="center"><img src="docs/assets/character-sheet.png" alt="Character model sheet" width="100%" /></p>
<p align="center"><img src="docs/assets/scene-gallery.png" alt="Storyboard frames" width="100%" /></p>
<p align="center"><img src="docs/assets/contact-sheet.png" alt="Contact sheet generated from an MP4" width="100%" /></p>

</details>

## How it works

```
src/studio_pencil2d_mcp/
├── server.py          MCP stdio server and tool definitions
├── cli.py             command-line entry point
├── engine/
│   ├── pclx.py        read and write Pencil2D .pclx archives
│   ├── skia_canvas.py drawing helpers (tapered Bézier strokes, gradients, blur)
│   ├── exporter.py    layer compositing, camera interpolation, ffmpeg export
│   └── contact_sheet.py
├── rigs/
│   └── anime_character.py   the built-in Bézier character rig
└── styles/            style packs, discovered automatically
```

- **Drawing.** The character and backgrounds are drawn as anti-aliased vector paths with Skia, then stored in the project as PNG bitmap frames. Each layer frame is cropped to its content.
- **Projects.** `.pclx` files are written as ZIP archives in the layout Pencil2D expects. Identical frame images are stored once, and PNGs are stored without recompression.
- **Export.** Layers are composited in memory and sent as raw RGBA frames into `ffmpeg`, so no temporary image files are written. When a frame is identical to the previous one (animating on twos, holds), it is reused instead of being composited again.

## Performance

These timings are for the demo shot above (1920×1080, 24 fps, 288 frames, 120 drawn keyframes across 5 layers, 6 worker processes), measured on one Windows machine with `benchmarks/bench_shot3.py`. The baseline is an earlier Pillow-based version of this project. Your numbers will vary.

| Stage | Pillow baseline | This project |
| :--- | ---: | ---: |
| Render 120 keyframes | 418.7 s | 22.4 s |
| Save `.pclx` | 82.7 MB | 30.2 MB (0.12 s) |
| Export 288 frames to MP4 | 421.4 s | 65.0 s |
| Total | 840.1 s | 87.5 s |

Note that the MCP `render_shot` tool renders in a single process. The 6-worker figure comes from the benchmark script.

## Troubleshooting

- **The server doesn't show up or fails to start.** Run the configured command yourself in a terminal: `/ABSOLUTE/PATH/TO/studio-pencil2d-mcp serve`. If nothing is printed and it waits for input, the server is fine, so the problem is in the client config. Check the path, then restart the client.
- **`No module named 'skia'`.** The client is running a different Python than the one you installed into. Use the full path to the command inside `.venv`.
- **`ffmpeg not found on PATH`.** Install ffmpeg, make sure `ffmpeg -version` works in a new terminal, then restart the client. Desktop apps only pick up `PATH` changes after a restart.
- **The file appeared somewhere unexpected.** You passed a relative path. Use absolute paths.

## License

[MIT](LICENSE)
