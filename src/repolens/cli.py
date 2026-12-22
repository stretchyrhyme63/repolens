"""Command-line interface for RepoLens."""

import argparse
import sys
from pathlib import Path

from .pack import format_pack_result, pack_directory
from .scan import format_scan_result, scan_directory


def _error(msg: str) -> None:
    sys.stderr.write(f"{msg}\n")


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog="repolens",
        description=(
            "Assemble selected source files into a reviewable "
            "Markdown document for AI coding conversations."
        ),
    )
    parser.add_argument(
        "--version", action="version", version="%(prog)s 0.1.0"
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="Scan directory and list files")
    scan_parser.add_argument(
        "root", nargs="?", default=".", help="Root directory to scan (default: current)"
    )
    scan_parser.add_argument("--json", action="store_true", help="Output as JSON")
    scan_parser.add_argument(
        "--no-git",
        action="store_true",
        help="Don't use Git for file listing; ignore .gitignore rules",
    )
    scan_parser.add_argument(
        "--include", action="append", default=[], help="Glob pattern to include (repeatable)"
    )
    scan_parser.add_argument(
        "--exclude", action="append", default=[], help="Glob pattern to exclude (repeatable)"
    )

    pack_parser = subparsers.add_parser("pack", help="Pack selected files into Markdown document")
    pack_parser.add_argument(
        "root", nargs="?", default=".", help="Root directory to pack (default: current)"
    )
    pack_parser.add_argument("--out", required=True, help="Output file path")
    pack_parser.add_argument(
        "--max-chars", type=int, default=60000, help="Maximum characters in output (default: 60000)"
    )
    pack_parser.add_argument(
        "--write", action="store_true", help="Write output file (default: preview only)"
    )
    pack_parser.add_argument(
        "--force", action="store_true", help="Overwrite existing output file"
    )
    pack_parser.add_argument(
        "--no-git",
        action="store_true",
        help="Don't use Git for file listing; ignore .gitignore rules",
    )
    pack_parser.add_argument(
        "--include", action="append", default=[], help="Glob pattern to include (repeatable)"
    )
    pack_parser.add_argument(
        "--exclude", action="append", default=[], help="Glob pattern to exclude (repeatable)"
    )

    return parser


def run_scan(args: argparse.Namespace) -> int:
    """Run the scan command."""
    root = Path(args.root).resolve()
    if not root.exists():
        _error(f"Error: Root path does not exist: {root}")
        return 1
    if not root.is_dir():
        _error(f"Error: Root path is not a directory: {root}")
        return 1

    try:
        result = scan_directory(
            root,
            use_git=not args.no_git,
            exclude_patterns=args.exclude,
            include_patterns=args.include,
        )
        output = format_scan_result(result, json_output=args.json)
        sys.stdout.write(f"{output}\n")
        return 0
    except Exception as e:
        _error(f"Error: {e}")
        return 1


def run_pack(args: argparse.Namespace) -> int:
    """Run the pack command."""
    root = Path(args.root).resolve()
    if not root.exists():
        _error(f"Error: Root path does not exist: {root}")
        return 1
    if not root.is_dir():
        _error(f"Error: Root path is not a directory: {root}")
        return 1

    output_path = Path(args.out)
    if not output_path.is_absolute():
        output_path = Path.cwd() / output_path

    try:
        result = pack_directory(
            root,
            output_path,
            max_chars=args.max_chars,
            write=args.write,
            force=args.force,
            use_git=not args.no_git,
            exclude_patterns=args.exclude,
            include_patterns=args.include,
        )
        output = format_pack_result(result)
        sys.stdout.write(f"{output}\n")
        return 0
    except FileExistsError as e:
        _error(f"Error: {e}")
        return 1
    except ValueError as e:
        _error(f"Error: {e}")
        return 1
    except Exception as e:
        _error(f"Error: {e}")
        return 1


def main(argv: list[str] | None = None) -> int:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args(argv)

    if args.command == "scan":
        return run_scan(args)
    elif args.command == "pack":
        return run_pack(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())