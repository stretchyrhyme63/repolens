"""Tests for CLI module."""

import json
import subprocess
import tempfile
from pathlib import Path

import pytest


class TestCLI:
    def run_cli(self, args: list, cwd: Path = None) -> subprocess.CompletedProcess:
        """Run the CLI as a subprocess."""
        cmd = ["python", "-m", "repolens"] + args
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    
    def test_scan_basic(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "utils.py").write_text("print('utils')")
            
            result = self.run_cli(["scan", str(root)], cwd=root)
            
            assert result.returncode == 0
            assert "SELECTED: main.py" in result.stdout
            assert "SELECTED: utils.py" in result.stdout
            assert "Total files: 2" in result.stdout
    
    def test_scan_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            
            result = self.run_cli(["scan", str(root), "--json"], cwd=root)
            
            assert result.returncode == 0
            data = json.loads(result.stdout)
            assert data["summary"]["total_files"] == 1
            assert data["summary"]["selected_files"] == 1
            assert len(data["files"]) == 1
            assert data["files"][0]["rel_path"] == "main.py"
    
    def test_scan_no_git(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / ".gitignore").write_text("*.py")
            
            result = self.run_cli(["scan", str(root), "--no-git"], cwd=root)
            
            assert result.returncode == 0
            assert "SELECTED: main.py" in result.stdout
    
    def test_scan_exclude(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "test.py").write_text("print('test')")
            
            result = self.run_cli(["scan", str(root), "--exclude", "test.py"], cwd=root)
            
            assert result.returncode == 0
            assert "SELECTED: main.py" in result.stdout
            assert "SKIPPED: test.py" in result.stdout
            assert "exclude:test.py" in result.stdout
    
    def test_scan_include(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "config.txt").write_text("config")
            
            result = self.run_cli(["scan", str(root), "--include", "*.py"], cwd=root)
            
            assert result.returncode == 0
            assert "SELECTED: main.py" in result.stdout
            assert "SKIPPED: config.txt" in result.stdout
            assert "include:no-match" in result.stdout
    
    def test_pack_preview(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output = root / "context.md"
            
            result = self.run_cli(["pack", str(root), "--out", str(output)], cwd=root)
            
            assert result.returncode == 0
            assert "PREVIEW MODE" in result.stdout
            assert not output.exists()
    
    def test_pack_write(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output = root / "context.md"
            
            result = self.run_cli(["pack", str(root), "--out", str(output), "--write"], cwd=root)
            
            assert result.returncode == 0
            assert "Written to" in result.stdout
            assert output.exists()
            content = output.read_text()
            assert "print('main')" in content
    
    def test_pack_force(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output = root / "context.md"
            output.write_text("old content")
            
            result = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--force"], cwd=root
            )
            
            assert result.returncode == 0
            content = output.read_text()
            assert "print('main')" in content
            assert "old content" not in content
    
    def test_pack_no_force_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output = root / "context.md"
            output.write_text("old content")
            
            result = self.run_cli(["pack", str(root), "--out", str(output), "--write"], cwd=root)
            
            assert result.returncode != 0
            assert "FileExistsError" in result.stderr or "exists" in result.stderr
    
    def test_pack_max_chars(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "small.py").write_text("x")
            (root / "large.py").write_text("x" * 1000)
            output = root / "context.md"
            
            result = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--max-chars", "500"], cwd=root
            )
            
            assert result.returncode == 0
            content = output.read_text()
            assert "small.py" in content
            # large.py appears in tree but not as a content section
            assert "## large.py" not in content
            assert "## small.py" in content
    
    def test_pack_exclude(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "test.py").write_text("print('test')")
            output = root / "context.md"
            
            result = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--exclude", "test.py"],
                cwd=root,
            )
            
            assert result.returncode == 0
            content = output.read_text()
            assert "main.py" in content
            assert "test.py" not in content
    
    def test_pack_include(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "config.txt").write_text("config")
            output = root / "context.md"
            
            result = self.run_cli(
                ["pack", str(root), "--out", str(output), "--write", "--include", "*.py"], cwd=root
            )
            
            assert result.returncode == 0
            content = output.read_text()
            assert "main.py" in content
            assert "config.txt" not in content
    
    def test_pack_credentials_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "secret.py").write_text('API_KEY = "abcdefghijklmnopqrstuvwxyz123456"')
            output = root / "context.md"
            
            result = self.run_cli(["pack", str(root), "--out", str(output), "--write"], cwd=root)
            
            assert result.returncode == 0
            content = output.read_text()
            assert "main.py" in content
            assert "secret.py" not in content
            assert "API_KEY" not in result.stdout
            assert "API_KEY" not in result.stderr
    
    def test_invalid_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir) / "nonexistent"
            
            result = self.run_cli(["scan", str(root)])
            
            assert result.returncode != 0
            assert "does not exist" in result.stderr
    
    def test_help(self):
        result = self.run_cli(["--help"])
        
        assert result.returncode == 0
        assert "repolens" in result.stdout
        assert "scan" in result.stdout
        assert "pack" in result.stdout
    
    def test_version(self):
        result = self.run_cli(["--version"])
        
        assert result.returncode == 0
        assert "0.1.0" in result.stdout


if __name__ == "__main__":
    pytest.main([__file__, "-v"])