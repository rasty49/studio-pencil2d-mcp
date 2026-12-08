"""CLI entrypoint for studio-pencil2d-mcp."""

import argparse
import json
import sys

from .engine.contact_sheet import make_contact_sheet_from_mp4, make_contact_sheet_from_pclx
from .engine.exporter import export_video
from .engine.pclx import Pencil2DProject
from .server import run_server
from .styles import list_styles


def main():
    parser = argparse.ArgumentParser(prog="studio-pencil2d-mcp", description="MCP server and command-line tools for Pencil2D projects")
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("serve", help="Start JSON-RPC 2.0 MCP stdio server")
    sub.add_parser("styles", help="List available auto-discovered style packs")

    p_ins = sub.add_parser("inspect", help="Inspect a .pclx file")
    p_ins.add_argument("project_path")

    p_exp = sub.add_parser("export", help="Export a .pclx file to MP4 via raw-pipe FFmpeg")
    p_exp.add_argument("project_path")
    p_exp.add_argument("-o", "--output", required=True)
    p_exp.add_argument("--fps", type=int)

    p_prev = sub.add_parser("preview", help="Generate a contact sheet from .pclx or .mp4")
    p_prev.add_argument("source_path")
    p_prev.add_argument("-o", "--output", required=True)
    p_prev.add_argument("--count", type=int, default=8)

    args = parser.parse_args()
    if args.cmd in (None, "serve"):
        run_server()
    elif args.cmd == "styles":
        print(json.dumps(list_styles(), indent=2))
    elif args.cmd == "inspect":
        print(json.dumps(Pencil2DProject.load(args.project_path).inspect_summary(), indent=2))
    elif args.cmd == "export":
        proj = Pencil2DProject.load(args.project_path)
        print(json.dumps(export_video(proj, args.output, fps=args.fps), indent=2))
    elif args.cmd == "preview":
        if args.source_path.lower().endswith(".pclx"):
            res = make_contact_sheet_from_pclx(Pencil2DProject.load(args.source_path), args.output, count=args.count)
        else:
            res = make_contact_sheet_from_mp4(args.source_path, args.output, count=args.count)
        print(json.dumps(res, indent=2))
    else:
        parser.print_help()
        sys.exit(1)
