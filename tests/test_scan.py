"""Tests for scan module."""

import subprocess
import tempfile
from pathlib import Path

import pytest

from repolens.scan import (
    ScanResult,
    format_scan_result,
    get_all_files,
    get_git_files,
    is_git_repo,
    scan_directory,
)


class TestGitRepo:
    def test_is_git_repo_true(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            subprocess.run(["git", "init"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@test.com"], cwd=root, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"], cwd=root, capture_output=True, check=True
            )
            (root / "test.py").write_text("print('hello')")
            subprocess.run(["git", "add", "test.py"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True
            )

            assert is_git_repo(root)

    def test_is_git_repo_false(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "test.py").write_text("print('hello')")

            assert not is_git_repo(root)


class TestGetGitFiles:
    def test_git_tracked_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            subprocess.run(["git", "init"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@test.com"], cwd=root, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"], cwd=root, capture_output=True, check=True
            )
            (root / "main.py").write_text("print('main')")
            (root / "utils.py").write_text("print('utils')")
            subprocess.run(["git", "add", "."], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True
            )

            files = get_git_files(root)
            rel_paths = {f.relative_to(root).as_posix() for f in files}
            assert "main.py" in rel_paths
            assert "utils.py" in rel_paths

    def test_git_untracked_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            subprocess.run(["git", "init"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@test.com"], cwd=root, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"], cwd=root, capture_output=True, check=True
            )
            (root / "main.py").write_text("print('main')")
            subprocess.run(["git", "add", "main.py"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True
            )

            (root / "new.py").write_text("print('new')")

            files = get_git_files(root)
            rel_paths = {f.relative_to(root).as_posix() for f in files}
            assert "main.py" in rel_paths
            assert "new.py" in rel_paths

    def test_git_ignored_files_excluded(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            subprocess.run(["git", "init"], cwd=root, capture_output=True, check=True)
            (root / "main.py").write_text("print('main')")
            (root / ".gitignore").write_text("*.log\nignored.txt")
            subprocess.run(["git", "add", "."], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True
            )

            (root / "debug.log").write_text("log")
            (root / "ignored.txt").write_text("ignored")

            files = get_git_files(root)
            rel_paths = {f.relative_to(root).as_posix() for f in files}
            assert "main.py" in rel_paths
            assert ".gitignore" in rel_paths
            assert "debug.log" not in rel_paths
            assert "ignored.txt" not in rel_paths


class TestGetAllFiles:
    def test_all_files_non_git(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "utils.py").write_text("print('utils')")
            subdir = root / "sub"
            subdir.mkdir()
            (subdir / "helper.py").write_text("print('helper')")

            files = get_all_files(root)
            rel_paths = {f.relative_to(root).as_posix() for f in files}
            assert "main.py" in rel_paths
            assert "utils.py" in rel_paths
            assert "sub/helper.py" in rel_paths


class TestScanDirectory:
    def test_scan_basic(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "utils.py").write_text("print('utils')")

            result = scan_directory(root, use_git=False)

            assert result.total_files == 2
            assert result.selected_files == 2
            assert result.skipped_files == 0
            assert result.total_bytes > 0

    def test_scan_with_git(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            subprocess.run(["git", "init"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@test.com"], cwd=root, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"], cwd=root, capture_output=True, check=True
            )
            (root / "main.py").write_text("print('main')")
            (root / "utils.py").write_text("print('utils')")
            subprocess.run(["git", "add", "."], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True
            )

            result = scan_directory(root, use_git=True)

            assert result.total_files == 2
            assert result.selected_files == 2

    def test_scan_excludes_git_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            subprocess.run(["git", "init"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "config", "user.email", "test@test.com"], cwd=root, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"], cwd=root, capture_output=True, check=True
            )
            (root / "main.py").write_text("print('main')")
            subprocess.run(["git", "add", "main.py"], cwd=root, capture_output=True, check=True)
            subprocess.run(
                ["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True
            )

            result = scan_directory(root, use_git=True)

            rel_paths = {f["rel_path"] for f in result.files}
            assert ".git/config" not in rel_paths
            assert "main.py" in rel_paths

    def test_scan_excludes_node_modules(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            node_modules = root / "node_modules"
            node_modules.mkdir()
            (node_modules / "package.json").write_text("{}")

            result = scan_directory(root, use_git=False)

            selected_paths = {f["rel_path"] for f in result.files if f["selected"]}
            skipped_paths = {f["rel_path"] for f in result.files if not f["selected"]}
            assert "main.py" in selected_paths
            assert "node_modules/package.json" in skipped_paths
            assert any(
                f["reason"] == "hard_excluded_dir"
                for f in result.files
                if f["rel_path"] == "node_modules/package.json"
            )

    def test_scan_excludes_env_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / ".env").write_text("SECRET=value")
            (root / ".env.local").write_text("LOCAL=value")

            result = scan_directory(root, use_git=False)

            selected_paths = {f["rel_path"] for f in result.files if f["selected"]}
            skipped_paths = {f["rel_path"] for f in result.files if not f["selected"]}
            assert "main.py" in selected_paths
            assert ".env" in skipped_paths
            assert ".env.local" in skipped_paths
            assert any(
                f["reason"] == "hard_excluded_file" for f in result.files if f["rel_path"] == ".env"
            )
            assert any(
                f["reason"] == "hard_excluded_file"
                for f in result.files
                if f["rel_path"] == ".env.local"
            )

    def test_scan_sorts_by_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "zebra.py").write_text("1")
            (root / "alpha.py").write_text("2")
            (root / "beta.py").write_text("3")

            result = scan_directory(root, use_git=False)

            paths = [f["rel_path"] for f in result.files if f["selected"]]
            assert paths == ["alpha.py", "beta.py", "zebra.py"]

    def test_scan_exclude_pattern(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "test.py").write_text("print('test')")

            result = scan_directory(root, use_git=False, exclude_patterns=["test.py"])

            selected = [f["rel_path"] for f in result.files if f["selected"]]
            assert "main.py" in selected
            assert "test.py" not in selected

    def test_scan_include_pattern(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "config.txt").write_text("config")

            result = scan_directory(root, use_git=False, include_patterns=["*.py"])

            selected = [f["rel_path"] for f in result.files if f["selected"]]
            assert "main.py" in selected
            assert "config.txt" not in selected

    def test_scan_exclude_overrides_include(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "test.py").write_text("print('test')")

            result = scan_directory(
                root, use_git=False, include_patterns=["*.py"], exclude_patterns=["test.py"]
            )

            selected = [f["rel_path"] for f in result.files if f["selected"]]
            assert "main.py" in selected
            assert "test.py" not in selected

    def test_scan_reasons_counted(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "image.png").write_bytes(b"fake png")
            (root / "large.py").write_bytes(b"x" * (1024 * 256 + 1))

            result = scan_directory(root, use_git=False)

            assert "disallowed_type" in result.reasons
            assert "too_large" in result.reasons

    def test_format_scan_result_text(self):
        result = ScanResult(
            files=[
                {"rel_path": "main.py", "bytes": 100, "selected": True, "reason": None},
                {
                    "rel_path": "test.py",
                    "bytes": 50,
                    "selected": False,
                    "reason": "exclude:test.py",
                },
            ],
            total_files=2,
            selected_files=1,
            skipped_files=1,
            total_bytes=150,
            selected_bytes=100,
            skipped_bytes=50,
            reasons={"exclude": 1},
        )

        output = format_scan_result(result, json_output=False)
        assert "SELECTED: main.py" in output
        assert "SKIPPED: test.py" in output
        assert "exclude:test.py" in output
        assert "Total files: 2" in output

    def test_format_scan_result_json(self):
        import json

        result = ScanResult(
            files=[
                {"rel_path": "main.py", "bytes": 100, "selected": True, "reason": None},
            ],
            total_files=1,
            selected_files=1,
            skipped_files=0,
            total_bytes=100,
            selected_bytes=100,
            skipped_bytes=0,
            reasons={},
        )

        output = format_scan_result(result, json_output=True)
        data = json.loads(output)
        assert data["summary"]["total_files"] == 1
        assert data["summary"]["selected_files"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
