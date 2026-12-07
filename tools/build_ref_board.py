"""
Generic local ref-board builder (no hardcoded project values).
Wraps pureref_mcp.server board functions so the factory/agents can call it via CLI.

Examples:
  python tools/build_ref_board.py build --source ./refs --out ./board.pur --title "My Board"
  python tools/build_ref_board.py preview --pur ./board.pur --out ./preview.jpg
"""
import argparse
import json
import sys
from pathlib import Path

# Make the local pureref-flamtiwork package importable without hardcoding user projects.
_HERE = Path(__file__).resolve().parent
_MCP_SRC = _HERE.parent.parent / "mcp" / "pureref-flamtiwork" / "src"
if str(_MCP_SRC) not in sys.path:
    sys.path.insert(0, str(_MCP_SRC))

from pureref_mcp import server  # type: ignore


def _print(obj):
    if isinstance(obj, str):
        print(obj)
    else:
        print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_build(args):
    res = server.board_build(
        source=args.source,
        out_pur=args.out,
        title=args.title or "",
        row_width_px=args.row_width,
        gap_px=args.gap,
        section_cards=not args.no_section_cards,
        preview=args.preview,
    )
    _print(res)
    return 0 if getattr(res, "get", lambda k, d=None: None)("ok", True) else 1


def cmd_add(args):
    images = args.images
    res = server.board_add_images(
        pur=args.pur,
        images=images,
        x=args.x,
        y=args.y,
        row_width_px=args.row_width,
        gap_px=args.gap,
        out_pur=args.out or "",
    )
    _print(res)
    return 0


def cmd_export(args):
    res = server.board_export(
        pur=args.pur,
        out_png=args.out,
        width=args.width,
        height=args.height,
        background=not args.no_background,
        borders=not args.no_borders,
        children=not args.no_children,
    )
    _print(res)
    return 0


def main():
    p = argparse.ArgumentParser(description="Generic PureRef board builder")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="Build a .pur board from a source folder")
    b.add_argument("--source", required=True)
    b.add_argument("--out", required=True, help="Output .pur path")
    b.add_argument("--title", default="")
    b.add_argument("--row-width", type=int, default=16000)
    b.add_argument("--gap", type=int, default=80)
    b.add_argument("--no-section-cards", action="store_true")
    b.add_argument("--preview", action="store_true")
    b.set_defaults(func=cmd_build)

    a = sub.add_parser("add", help="Add images to an existing .pur")
    a.add_argument("--pur", required=True)
    a.add_argument("--images", nargs="+", required=True)
    a.add_argument("--out", default="")
    a.add_argument("--x", type=int, default=0)
    a.add_argument("--y", type=int, default=0)
    a.add_argument("--row-width", type=int, default=8000)
    a.add_argument("--gap", type=int, default=80)
    a.set_defaults(func=cmd_add)

    e = sub.add_parser("export", help="Export .pur to PNG")
    e.add_argument("--pur", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--width", type=int, default=-1)
    e.add_argument("--height", type=int, default=-1)
    e.add_argument("--no-background", action="store_true")
    e.add_argument("--no-borders", action="store_true")
    e.add_argument("--no-children", action="store_true")
    e.set_defaults(func=cmd_export)

    args = p.parse_args()
    raise SystemExit(args.func(args))


if __name__ == "__main__":
    main()
