"""File scanning and inventory for RepoLens."""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .filters import get_file_info


@dataclass
class ScanResult:
    """Result of a scan operation."""
    files: list[dict[str, Any]]
    total_files: int
    selected_files: int
    skipped_files: int
    total_bytes: int
    selected_bytes: int
    skipped_bytes: int
    reasons: dict[str, int]


def is_git_repo(root: Path) -> bool:
    """Check if the root is a Git repository."""
    git_dir = root / ".git"
    return git_dir.exists() and (git_dir.is_dir() or git_dir.is_file())


def get_git_files(root: Path) -> list[Path]:
    """Get tracked and untracked non-ignored files from Git using NUL separators."""
    try:
        result = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "ls-files",
                "-z",
                "--others",
                "--exclude-standard",
                "--cached",
            ],
            capture_output=True,
            text=False,
            check=True,
        )
        files = []
        for entry in result.stdout.split(b"\x00"):
            if entry:
                try:
                    path = root / entry.decode("utf-8")
                    if path.is_file() and not path.is_symlink():
                        files.append(path)
                except (UnicodeDecodeError, ValueError):
                    continue
        return files
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return []


def get_all_files(root: Path) -> list[Path]:
    """Get all files in directory tree (for non-Git roots with --no-git)."""
    files = []
    try:
        for entry in root.rglob("*"):
            if entry.is_file() and not entry.is_symlink():
                files.append(entry)
    except (OSError, PermissionError):
        pass
    return files


def scan_directory(
    root: Path,
    use_git: bool = True,
    exclude_patterns: list[str] | None = None,
    include_patterns: list[str] | None = None,
) -> ScanResult:
    """Scan a directory and return file inventory."""
    if exclude_patterns is None:
        exclude_patterns = []
    if include_patterns is None:
        include_patterns = []
    
    root = root.resolve()
    
    if use_git and is_git_repo(root):
        file_paths = get_git_files(root)
    else:
        if use_git and not is_git_repo(root):
            pass
        file_paths = get_all_files(root)
    
    file_infos = []
    for path in file_paths:
        info = get_file_info(path, root, exclude_patterns, include_patterns)
        file_infos.append(info)
    
    file_infos.sort(key=lambda x: x["rel_path"])
    
    total_files = len(file_infos)
    selected_files = sum(1 for f in file_infos if f["selected"])
    skipped_files = total_files - selected_files
    total_bytes = sum(f["bytes"] for f in file_infos)
    selected_bytes = sum(f["bytes"] for f in file_infos if f["selected"])
    skipped_bytes = total_bytes - selected_bytes
    
    reasons = {}
    for f in file_infos:
        if not f["selected"] and f["reason"]:
            reason = f["reason"].split(":")[0]
            reasons[reason] = reasons.get(reason, 0) + 1
    
    return ScanResult(
        files=file_infos,
        total_files=total_files,
        selected_files=selected_files,
        skipped_files=skipped_files,
        total_bytes=total_bytes,
        selected_bytes=selected_bytes,
        skipped_bytes=skipped_bytes,
        reasons=reasons,
    )


def format_scan_result(result: ScanResult, json_output: bool = False) -> str:
    """Format scan result for output."""
    if json_output:
        output = {
            "files": result.files,
            "summary": {
                "total_files": result.total_files,
                "selected_files": result.selected_files,
                "skipped_files": result.skipped_files,
                "total_bytes": result.total_bytes,
                "selected_bytes": result.selected_bytes,
                "skipped_bytes": result.skipped_bytes,
                "skip_reasons": result.reasons,
            },
        }
        return json.dumps(output, indent=2)
    
    lines = []
    for f in result.files:
        status = "SELECTED" if f["selected"] else "SKIPPED"
        reason = f" ({f['reason']})" if f["reason"] else ""
        lines.append(f"{status}: {f['rel_path']} [{f['bytes']} bytes]{reason}")
    
    lines.append("")
    lines.append(f"Total files: {result.total_files}")
    lines.append(f"Selected: {result.selected_files} ({result.selected_bytes} bytes)")
    lines.append(f"Skipped: {result.skipped_files} ({result.skipped_bytes} bytes)")
    if result.reasons:
        lines.append("Skip reasons:")
        for reason, count in sorted(result.reasons.items()):
            lines.append(f"  {reason}: {count}")
    
    return "\n".join(lines)