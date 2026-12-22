"""Manifest and document generation for RepoLens."""

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class PackResult:
    """Result of a pack operation."""
    output_path: Path
    total_chars: int
    files_included: int
    files_skipped: int
    files_credentials: int
    files_too_large: int
    preview: bool


def build_file_tree(files: list[dict[str, Any]]) -> str:
    """Build a tree representation of included files."""
    if not files:
        return "(empty)"
    
    tree = {}
    for f in files:
        if not f["selected"]:
            continue
        parts = f["rel_path"].split("/")
        node = tree
        for part in parts[:-1]:
            if part not in node:
                node[part] = {}
            node = node[part]
        node[parts[-1]] = None
    
    def render_tree(node: dict, prefix: str = "", _is_last: bool = True) -> list[str]:
        lines = []
        items = list(node.items())
        for i, (name, child) in enumerate(items):
            is_last_item = i == len(items) - 1
            connector = "└── " if is_last_item else "├── "
            lines.append(f"{prefix}{connector}{name}")
            if child is not None:
                extension = "    " if is_last_item else "│   "
                lines.extend(render_tree(child, prefix + extension, is_last_item))
        return lines
    
    return "\n".join(render_tree(tree))


def choose_fence(content: str) -> str:
    """Choose a fence longer than any backtick run in content."""
    max_backticks = 0
    current = 0
    for ch in content:
        if ch == "`":
            current += 1
            max_backticks = max(max_backticks, current)
        else:
            current = 0
    return "`" * (max_backticks + 3)


def escape_path(path: str) -> str:
    """Escape unusual characters in path for Markdown."""
    return path.replace("`", "\\`").replace("[", "\\[").replace("]", "\\]")


def render_document(
    files: list[dict[str, Any]], max_chars: int, root: Path
) -> tuple[str, list[dict[str, Any]], int]:
    """Render the Markdown document with character budget.

    Returns (rendered_content, included_files, total_chars).
    """
    selected_files = [f for f in files if f["selected"]]
    selected_files.sort(key=lambda x: x["rel_path"])

    manifest_lines = [
        "# RepoLens Context Manifest",
        "",
        f"Files included: {len(selected_files)}",
        f"Character budget: {max_chars:,}",
        f"Approximate token estimate: {max_chars // 4:,} (rough chars/4)",
        "",
    ]
    manifest = "\n".join(manifest_lines)

    tree = build_file_tree(files)
    tree_section = f"\n## Included Files\n\n```\n{tree}\n```\n"

    header = manifest + tree_section

    if len(header) > max_chars:
        raise ValueError(
            f"Character budget {max_chars} too small for manifest "
            f"({len(header)} chars)"
        )

    current_chars = len(header)
    included_files = []
    content_parts = [header]

    for f in selected_files:
        try:
            content = (root / f["rel_path"]).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue

        fence = choose_fence(content)
        rel_path = escape_path(f["rel_path"])
        file_header = f"\n## {rel_path}\n\n{fence}\n{content}\n{fence}\n"
        file_chars = len(file_header)

        if current_chars + file_chars > max_chars:
            continue

        content_parts.append(file_header)
        current_chars += file_chars
        included_files.append(f)

    rendered = "".join(content_parts)
    return rendered, included_files, current_chars


def pack_directory(
    root: Path,
    output_path: Path,
    max_chars: int = 60000,
    write: bool = False,
    force: bool = False,
    use_git: bool = True,
    exclude_patterns: list[str] | None = None,
    include_patterns: list[str] | None = None,
) -> PackResult:
    """Pack selected files into a Markdown document."""
    from .scan import scan_directory
    
    root = root.resolve()
    output_path = output_path.resolve()
    
    if output_path == root:
        raise ValueError("Output path cannot be the source root")
    
    if output_path.exists() and output_path.is_file():
        if not force:
            raise FileExistsError(f"Output file exists: {output_path}. Use --force to overwrite.")
        if output_path.samefile(root):
            raise ValueError("Output path collides with source root")
    
    # Exclude the output file from the scan (in case it's outside root but we want to be safe)
    try:
        output_rel = output_path.relative_to(root)
        output_rel_str = str(output_rel).replace("\\", "/")
        all_exclude = list(exclude_patterns or []) + [output_rel_str]
    except ValueError:
        all_exclude = list(exclude_patterns or [])
    
    scan_result = scan_directory(root, use_git, all_exclude, include_patterns)
    
    rendered, included_files, total_chars = render_document(scan_result.files, max_chars, root)
    
    files_credentials = sum(
        1
        for f in scan_result.files
        if not f["selected"] and f["reason"] and f["reason"].startswith("credentials:")
    )
    files_too_large = sum(
        1
        for f in scan_result.files
        if not f["selected"] and f["reason"] == "too_large"
    )

    preview_lines = [
        "RepoLens Pack Preview",
        f"Root: {root}",
        f"Output: {output_path}",
        f"Max chars: {max_chars:,}",
        "",
        f"Files selected: {scan_result.selected_files}",
        f"Files included in output: {len(included_files)}",
        f"Files skipped (budget): {scan_result.selected_files - len(included_files)}",
        f"Files with credentials: {files_credentials}",
        f"Files too large: {files_too_large}",
        f"Total rendered chars: {total_chars:,}",
        "",
        "Included files:",
    ]
    for f in included_files:
        preview_lines.append(f"  {f['rel_path']} [{f['bytes']} bytes]")

    _ = "\n".join(preview_lines)

    if write:
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", newline="\n", delete=False, suffix=".md"
            ) as tf:
                temp_path = Path(tf.name)
                tf.write(rendered)
            temp_path.replace(output_path)
        except Exception:
            if temp_path and temp_path.exists():
                temp_path.unlink()
            raise
    
    return PackResult(
        output_path=output_path,
        total_chars=total_chars,
        files_included=len(included_files),
        files_skipped=scan_result.selected_files - len(included_files),
        files_credentials=files_credentials,
        files_too_large=files_too_large,
        preview=not write,
    )


def format_pack_result(result: PackResult) -> str:
    """Format pack result for output."""
    if result.preview:
        return (
            f"PREVIEW MODE - use --write to save\n\n{result.output_path}\n"
            f"{result.total_chars:,} chars\n{result.files_included} files included"
        )
    return (
        f"Written to {result.output_path}\n{result.total_chars:,} chars\n"
        f"{result.files_included} files included"
    )