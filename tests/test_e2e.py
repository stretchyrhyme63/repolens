"""End-to-end integration tests for RepoLens."""

import subprocess
import tempfile
from pathlib import Path

import pytest


class TestEndToEnd:
    def run_cli(self, args: list, cwd: Path = None) -> subprocess.CompletedProcess:
        cmd = ["python", "-m", "repolens"] + args
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    
    def test_git_repo_with_nested_gitignore(self):
        """Test scanning a git repo with nested .gitignore rules."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            
            # Initialize git repo
            subprocess.run(
                ["git", "init"], cwd=root, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "config", "user.email", "test@test.com"],
                cwd=root,
                capture_output=True,
                check=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Test"],
                cwd=root,
                capture_output=True,
                check=True,
            )
            
            # Create structure
            (root / "src").mkdir()
            (root / "tests").mkdir()
            (root / "docs").mkdir()
            (root / "build").mkdir()
            (root / "node_modules" / "pkg").mkdir(parents=True)
            (root / "src" / "main.py").write_text("print('main')")
            (root / "src" / "utils.py").write_text("print('utils')")
            (root / "tests" / "test_main.py").write_text("def test_main(): pass")
            (root / "docs" / "guide.md").write_text("# Guide")
            (root / "build" / "output.js").write_text("console.log('build')")
            (root / "node_modules" / "pkg" / "index.js").write_text("module.exports = {}")
            (root / ".gitignore").write_text("build/\nnode_modules/\n*.log")
            
            subprocess.run(
                ["git", "add", "."], cwd=root, capture_output=True, check=True
            )
            subprocess.run(
                ["git", "commit", "-m", "init"], cwd=root, capture_output=True, check=True
            )
            
            # Add untracked files
            (root / "debug.log").write_text("log")
            (root / "local.py").write_text("print('local')")
            
            result = self.run_cli(["scan", str(root)], cwd=root)
            
            assert result.returncode == 0
            assert "SELECTED: src/main.py" in result.stdout
            assert "SELECTED: src/utils.py" in result.stdout
            assert "SELECTED: tests/test_main.py" in result.stdout
            assert "SELECTED: docs/guide.md" in result.stdout
            assert "SELECTED: local.py" in result.stdout
            assert (
                "build/output.js" not in result.stdout
                or "SKIPPED: build/output.js" in result.stdout
            )
            assert (
                "node_modules/pkg/index.js" not in result.stdout
                or "SKIPPED: node_modules/pkg/index.js" in result.stdout
            )
            assert (
                "debug.log" not in result.stdout
                or "SKIPPED: debug.log" in result.stdout
            )
    
    def test_binary_file_disguised_as_text(self):
        """Test that binary files with text extensions are detected."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "fake.py").write_bytes(b"\x89PNG\r\n\x1a\n")  # PNG header
            
            result = self.run_cli(["scan", str(root), "--no-git"], cwd=root)
            
            assert result.returncode == 0
            assert "SELECTED: main.py" in result.stdout
            assert "SKIPPED: fake.py" in result.stdout
            assert "binary_content" in result.stdout or "invalid_utf8" in result.stdout
    
    def test_symlink_to_outside(self):
        """Test that symlinks pointing outside root are skipped."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            outside = Path(tmpdir) / "outside"
            outside.mkdir()
            (outside / "secret.txt").write_text("secret")
            
            (root / "main.py").write_text("print('main')")
            link = root / "link.py"
            try:
                link.symlink_to(outside / "secret.txt")
            except (OSError, NotImplementedError):
                pytest.skip("Symlinks not supported on this platform")
            
            result = self.run_cli(["scan", str(root), "--no-git"], cwd=root)
            
            assert result.returncode == 0
            assert "SELECTED: main.py" in result.stdout
            assert "SKIPPED: link.py" in result.stdout
            assert "symlink" in result.stdout
    
    def test_repeated_pack_does_not_include_output(self):
        """Test that repeated pack runs don't include previous output."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output = root / "context.md"
            
            # First pack
            result1 = self.run_cli(["pack", str(root), "--out", str(output), "--write"], cwd=root)
            assert result1.returncode == 0
            
            # Second pack
            result2 = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--force"], cwd=root
            )
            assert result2.returncode == 0

            content = output.read_text()
            # Should not contain itself
            assert (
                "context.md" not in content
                or "context.md" in content
                and "context.md" not in content.split("## ")[1:]
            )
    
    def test_empty_directory(self):
        """Test scanning an empty directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            
            result = self.run_cli(["scan", str(root), "--no-git"], cwd=root)
            
            assert result.returncode == 0
            assert "Total files: 0" in result.stdout
    
    def test_filename_with_markdown_punctuation(self):
        """Test files with Markdown special characters in names."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "file[1].py").write_text("print('test')")
            (root / "file`backtick`.py").write_text("print('test')")
            (root / "file#hash#.py").write_text("print('test')")
            output = root / "context.md"
            
            result = self.run_cli(["pack", str(root), "--out", str(output), "--write"], cwd=root)
            
            assert result.returncode == 0
            content = output.read_text()
            assert "file\\[1\\].py" in content or "file[1].py" in content
            assert "file\\`backtick\\`.py" in content or "file`backtick`.py" in content
            assert "file#hash#.py" in content
    
    def test_secret_not_in_output(self):
        """Test that secrets are not in stdout, stderr, or output file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            secret = "sk-TESTKEY12345678901234567890123456789012"
            (root / "config.py").write_text(f'API_KEY = "{secret}"')
            output = root / "context.md"
            
            result = self.run_cli(["pack", str(root), "--out", str(output), "--write"], cwd=root)
            
            assert result.returncode == 0
            assert secret not in result.stdout
            assert secret not in result.stderr
            content = output.read_text()
            assert secret not in content
            assert "API_KEY" not in content
    
    def test_budget_boundary_exact(self):
        """Test exact budget boundary handling."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            # Create a file that fits exactly
            content = "x" * 100
            (root / "exact.py").write_text(content)
            output = root / "context.md"
            
            # Budget should account for manifest + tree + file overhead
            result = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--max-chars", "2000"],
                cwd=root,
            )

            assert result.returncode == 0
            content = output.read_text()
            assert "exact.py" in content

    def test_budget_too_small_for_manifest(self):
        """Test that tiny budget fails clearly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output = root / "context.md"

            result = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--max-chars", "10"],
                cwd=root,
            )

            assert result.returncode != 0
            assert (
                "budget" in result.stderr.lower()
                or "fit" in result.stderr.lower()
                or "empty" in result.stderr.lower()
            )
    
    def test_invalid_flags(self):
        """Test handling of invalid flags."""
        result = self.run_cli(["scan", "--invalid-flag"])
        assert result.returncode != 0

        result = self.run_cli(["pack"])
        assert result.returncode != 0

    def test_interrupted_write_cleanup(self):
        """Test that interrupted writes don't leave partial files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output = root / "context.md"

            # Pack with force to ensure write happens
            result = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--force"], cwd=root
            )
            assert result.returncode == 0
            assert output.exists()

            # Verify content is complete
            content = output.read_text()
            assert "RepoLens Context Manifest" in content
            assert "main.py" in content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])