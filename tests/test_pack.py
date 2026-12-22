"""Tests for pack module."""

import tempfile
from pathlib import Path

import pytest

from repolens.pack import (
    PackResult,
    build_file_tree,
    choose_fence,
    escape_path,
    format_pack_result,
    pack_directory,
    render_document,
)


class TestBuildFileTree:
    def test_empty_tree(self):
        files = []
        tree = build_file_tree(files)
        assert tree == "(empty)"
    
    def test_flat_files(self):
        files = [
            {"rel_path": "main.py", "selected": True},
            {"rel_path": "utils.py", "selected": True},
        ]
        tree = build_file_tree(files)
        assert "main.py" in tree
        assert "utils.py" in tree
    
    def test_nested_files(self):
        files = [
            {"rel_path": "src/main.py", "selected": True},
            {"rel_path": "src/utils.py", "selected": True},
            {"rel_path": "tests/test_main.py", "selected": True},
        ]
        tree = build_file_tree(files)
        assert "src" in tree
        assert "tests" in tree
        assert "main.py" in tree
        assert "test_main.py" in tree
    
    def test_skipped_files_not_in_tree(self):
        files = [
            {"rel_path": "main.py", "selected": True},
            {"rel_path": "ignored.py", "selected": False},
        ]
        tree = build_file_tree(files)
        assert "main.py" in tree
        assert "ignored.py" not in tree


class TestChooseFence:
    def test_no_backticks(self):
        content = "print('hello')"
        fence = choose_fence(content)
        assert fence == "```"
    
    def test_single_backticks(self):
        content = "Use `code` here"
        fence = choose_fence(content)
        assert fence == "````"
    
    def test_triple_backticks(self):
        content = "```python\nprint('hello')\n```"
        fence = choose_fence(content)
        assert fence == "``````"
    
    def test_multiple_backtick_runs(self):
        content = "`one` and ```three```"
        fence = choose_fence(content)
        assert fence == "``````"


class TestEscapePath:
    def test_normal_path(self):
        assert escape_path("src/main.py") == "src/main.py"
    
    def test_backticks_escaped(self):
        assert escape_path("file`name.py") == "file\\`name.py"
    
    def test_brackets_escaped(self):
        assert escape_path("file[name].py") == "file\\[name\\].py"


class TestRenderDocument:
    def test_render_basic(self):
        files = [
            {"rel_path": "main.py", "bytes": 20, "selected": True, "path": "main.py"},
        ]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('hello')")
            
            rendered, included, total_chars = render_document(files, 1000, root)
            
            assert len(included) == 1
            assert included[0]["rel_path"] == "main.py"
            assert "print('hello')" in rendered
            assert total_chars > 0
    
    def test_render_multiple_files(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "utils.py").write_text("print('utils')")
            
            files = [
                {
                    "rel_path": "main.py",
                    "bytes": 20,
                    "selected": True,
                    "path": str(root / "main.py"),
                },
                {
                    "rel_path": "utils.py",
                    "bytes": 20,
                    "selected": True,
                    "path": str(root / "utils.py"),
                },
            ]
            
            rendered, included, total_chars = render_document(files, 1000, root)
            
            assert len(included) == 2
            assert "print('main')" in rendered
            assert "print('utils')" in rendered
    
    def test_render_respects_budget(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "small.py").write_text("x")
            (root / "large.py").write_text("x" * 1000)
            
            files = [
                {
                    "rel_path": "large.py",
                    "bytes": 1000,
                    "selected": True,
                    "path": str(root / "large.py"),
                },
                {
                    "rel_path": "small.py",
                    "bytes": 1,
                    "selected": True,
                    "path": str(root / "small.py"),
                },
            ]
            
            rendered, included, total_chars = render_document(files, 500, root)
            
            assert len(included) == 1
            assert included[0]["rel_path"] == "small.py"
            assert total_chars <= 500
    
    def test_render_skips_non_selected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "ignored.py").write_text("print('ignored')")
            
            files = [
                {
                    "rel_path": "main.py",
                    "bytes": 20,
                    "selected": True,
                    "path": str(root / "main.py"),
                },
                {
                    "rel_path": "ignored.py",
                    "bytes": 20,
                    "selected": False,
                    "path": str(root / "ignored.py"),
                },
            ]
            
            rendered, included, total_chars = render_document(files, 1000, root)
            
            assert len(included) == 1
            assert included[0]["rel_path"] == "main.py"
            assert "ignored" not in rendered
    
    def test_render_includes_manifest(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            
            files = [
                {
                    "rel_path": "main.py",
                    "bytes": 20,
                    "selected": True,
                    "path": str(root / "main.py"),
                },
            ]
            
            rendered, included, total_chars = render_document(files, 1000, root)
            
            assert "RepoLens Context Manifest" in rendered
            assert "Files included: 1" in rendered
            assert "Approximate token estimate" in rendered
            assert "Included Files" in rendered


class TestPackDirectory:
    def test_pack_preview(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output_path = root / "context.md"
            
            result = pack_directory(root, output_path, max_chars=1000, write=False)
            
            assert result.preview is True
            assert result.files_included == 1
            assert result.total_chars > 0
            assert not output_path.exists()
    
    def test_pack_write(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output_path = root / "context.md"
            
            result = pack_directory(root, output_path, max_chars=1000, write=True)
            
            assert result.preview is False
            assert result.files_included == 1
            assert output_path.exists()
            content = output_path.read_text()
            assert "print('main')" in content
    
    def test_pack_force_overwrite(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output_path = root / "context.md"
            output_path.write_text("old content")
            
            result = pack_directory(root, output_path, max_chars=1000, write=True, force=True)
            
            assert result.preview is False
            content = output_path.read_text()
            assert "print('main')" in content
            assert "old content" not in content
    
    def test_pack_without_force_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output_path = root / "context.md"
            output_path.write_text("old content")
            
            with pytest.raises(FileExistsError):
                pack_directory(root, output_path, max_chars=1000, write=True, force=False)
    
    def test_pack_output_inside_subdir_works(self):
        """Output file in subdirectory should work (excluded from scan)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "sub").mkdir()
            output_path = root / "sub" / "context.md"
            
            result = pack_directory(root, output_path, max_chars=1000, write=True)
            
            assert result.files_included == 1
            assert output_path.exists()
            content = output_path.read_text()
            assert "main.py" in content
    
    def test_pack_excludes_output_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            output_path = Path(tmpdir) / "output" / "context.md"
            output_path.parent.mkdir()
            
            pack_directory(root, output_path, max_chars=1000, write=True)
            
            content = output_path.read_text()
            assert "context.md" not in content
    
    def test_pack_credentials_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "secret.py").write_text('API_KEY = "abcdefghijklmnopqrstuvwxyz123456"')
            output_path = root / "context.md"
            
            result = pack_directory(root, output_path, max_chars=1000, write=True)
            
            assert result.files_credentials == 1
            assert result.files_included == 1
            content = output_path.read_text()
            assert "secret.py" not in content
    
    def test_pack_too_large_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "large.py").write_text("x" * (256 * 1024 + 100))
            output_path = root / "context.md"
            
            result = pack_directory(root, output_path, max_chars=1000, write=True)
            
            assert result.files_too_large == 1
            assert result.files_included == 1
    
    def test_pack_exclude_pattern(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "test.py").write_text("print('test')")
            output_path = root / "context.md"
            
            result = pack_directory(
                root, output_path, max_chars=1000, write=True, exclude_patterns=["test.py"]
            )
            
            assert result.files_included == 1
            content = output_path.read_text()
            assert "main.py" in content
            assert "test.py" not in content
    
    def test_pack_include_pattern(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "main.py").write_text("print('main')")
            (root / "config.txt").write_text("config")
            output_path = root / "context.md"
            
            result = pack_directory(
                root, output_path, max_chars=1000, write=True, include_patterns=["*.py"]
            )
            
            assert result.files_included == 1
            content = output_path.read_text()
            assert "main.py" in content
            assert "config.txt" not in content


class TestFormatPackResult:
    def test_format_preview(self):
        result = PackResult(
            output_path=Path("context.md"),
            total_chars=1000,
            files_included=5,
            files_skipped=2,
            files_credentials=1,
            files_too_large=0,
            preview=True,
        )
        
        output = format_pack_result(result)
        assert "PREVIEW MODE" in output
        assert "1,000" in output
        assert "5 files included" in output
    
    def test_format_written(self):
        result = PackResult(
            output_path=Path("context.md"),
            total_chars=1000,
            files_included=5,
            files_skipped=2,
            files_credentials=1,
            files_too_large=0,
            preview=False,
        )
        
        output = format_pack_result(result)
        assert "Written to" in output
        assert "1,000" in output
        assert "5 files included" in output


if __name__ == "__main__":
    pytest.main([__file__, "-v"])