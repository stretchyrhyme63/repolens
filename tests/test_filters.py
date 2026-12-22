"""Tests for filters module."""

import tempfile
from pathlib import Path

import pytest

from repolens.filters import (
    MAX_FILE_SIZE,
    detect_credentials,
    get_file_info,
    is_allowed_extension,
    is_binary_content,
    is_hard_excluded_dir,
    is_hard_excluded_file,
    is_valid_utf8,
    should_exclude_path,
)


class TestAllowedExtensions:
    def test_python_files_allowed(self):
        assert is_allowed_extension(Path("test.py"))
        assert is_allowed_extension(Path("src/module.py"))
    
    def test_javascript_files_allowed(self):
        assert is_allowed_extension(Path("app.js"))
        assert is_allowed_extension(Path("component.jsx"))
        assert is_allowed_extension(Path("types.ts"))
        assert is_allowed_extension(Path("component.tsx"))
    
    def test_config_files_allowed(self):
        assert is_allowed_extension(Path("config.json"))
        assert is_allowed_extension(Path("settings.yaml"))
        assert is_allowed_extension(Path("pyproject.toml"))
        assert is_allowed_extension(Path("setup.cfg"))
    
    def test_markdown_files_allowed(self):
        assert is_allowed_extension(Path("README.md"))
        assert is_allowed_extension(Path("docs/guide.md"))
    
    def test_special_files_allowed(self):
        assert is_allowed_extension(Path("Makefile"))
        assert is_allowed_extension(Path("Dockerfile"))
        assert is_allowed_extension(Path(".gitignore"))
        assert is_allowed_extension(Path("LICENSE"))
    
    def test_disallowed_extensions(self):
        assert not is_allowed_extension(Path("image.png"))
        assert not is_allowed_extension(Path("binary.exe"))
        assert not is_allowed_extension(Path("data.bin"))
        assert not is_allowed_extension(Path("archive.zip"))


class TestHardExclusions:
    def test_hard_excluded_dirs(self):
        assert is_hard_excluded_dir(".git")
        assert is_hard_excluded_dir("node_modules")
        assert is_hard_excluded_dir("__pycache__")
        assert is_hard_excluded_dir("venv")
        assert is_hard_excluded_dir(".venv")
        assert is_hard_excluded_dir("dist")
        assert is_hard_excluded_dir("build")
    
    def test_not_hard_excluded_dirs(self):
        assert not is_hard_excluded_dir("src")
        assert not is_hard_excluded_dir("tests")
        assert not is_hard_excluded_dir("docs")
    
    def test_hard_excluded_files(self):
        assert is_hard_excluded_file(".env")
        assert is_hard_excluded_file(".env.local")
        assert is_hard_excluded_file(".env.production")
        assert is_hard_excluded_file(".env.development.local")
    
    def test_not_hard_excluded_files(self):
        assert not is_hard_excluded_file("config.env")
        assert not is_hard_excluded_file(".env.example")


class TestGlobPatterns:
    def test_exclude_pattern(self):
        excluded, reason = should_exclude_path(Path("src/test.py"), ["test*.py"], [])
        assert excluded
        assert reason == "exclude:test*.py"
    
    def test_include_pattern_match(self):
        excluded, reason = should_exclude_path(Path("src/main.py"), [], ["*.py"])
        assert not excluded
    
    def test_include_pattern_no_match(self):
        excluded, reason = should_exclude_path(Path("src/main.txt"), [], ["*.py"])
        assert excluded
        assert reason == "include:no-match"
    
    def test_exclude_overrides_include(self):
        excluded, reason = should_exclude_path(Path("src/test.py"), ["test*.py"], ["*.py"])
        assert excluded
        assert reason == "exclude:test*.py"
    
    def test_directory_pattern(self):
        excluded, reason = should_exclude_path(Path("tests/unit/test.py"), ["tests/**"], [])
        assert excluded
    
    def test_filename_only_pattern(self):
        excluded, reason = should_exclude_path(Path("src/config.py"), [], ["config.py"])
        assert not excluded


class TestCredentialDetection:
    def test_private_key_detection(self):
        content = "-----BEGIN RSA PRIVATE KEY-----\nMIIEow...\n-----END RSA PRIVATE KEY-----"
        categories = detect_credentials(content)
        assert "private_key" in categories
    
    def test_aws_key_detection(self):
        content = "AWS_ACCESS_KEY_ID=AKIATESTKEY123456789"
        categories = detect_credentials(content)
        assert "aws_key" in categories
    
    def test_github_token_detection(self):
        content = "GITHUB_TOKEN=ghp_TESTTOKEN123456789012345678901234567890123456"
        categories = detect_credentials(content)
        assert "github_token" in categories
    
    def test_gitlab_token_detection(self):
        content = "GITLAB_TOKEN=glpat-TESTTOKEN12345678901234"
        categories = detect_credentials(content)
        assert "gitlab_token" in categories
    
    def test_slack_token_detection(self):
        # Use a test token that doesn't match GitHub's secret scanning pattern
        content = "SLACK_TOKEN=xoxb-TESTTOKEN123456"
        categories = detect_credentials(content)
        assert "slack_token" in categories
    
    def test_openai_key_detection(self):
        # Use a test token that doesn't match GitHub's secret scanning pattern
        content = "OPENAI_API_KEY=sk-TESTKEY12345678901234567890123456789012"
        categories = detect_credentials(content)
        assert "openai_key" in categories
    
    def test_api_key_detection(self):
        content = 'API_KEY = "abcdefghijklmnopqrstuvwxyz123456"'
        categories = detect_credentials(content)
        assert "api_key" in categories
    
    def test_secret_detection(self):
        content = 'SECRET = "mysecretvalue123456"'
        categories = detect_credentials(content)
        assert "secret" in categories
    
    def test_password_detection(self):
        content = 'PASSWORD = "mypassword123456"'
        categories = detect_credentials(content)
        assert "password" in categories
    
    def test_no_false_positives(self):
        content = "def test_function():\n    return 'hello world'"
        categories = detect_credentials(content)
        assert len(categories) == 0
    
    def test_multiple_credentials(self):
        content = """
        API_KEY = "abcdefghijklmnopqrstuvwxyz123456"
        SECRET = "mysecretvalue123456"
        """
        categories = detect_credentials(content)
        assert "api_key" in categories
        assert "secret" in categories


class TestBinaryAndEncoding:
    def test_binary_content_detection(self):
        assert is_binary_content(b"hello\x00world")
        assert not is_binary_content(b"hello world")
    
    def test_valid_utf8(self):
        assert is_valid_utf8(b"hello world")
        assert is_valid_utf8(b"hello world")
        assert is_valid_utf8("café".encode())
        assert is_valid_utf8("🚀".encode())
    
    def test_invalid_utf8(self):
        assert not is_valid_utf8(b"\xff\xfe")


class TestGetFileInfo:
    def test_normal_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "test.py"
            test_file.write_text("print('hello')")
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is True
            assert info["reason"] is None
            assert info["bytes"] > 0
    
    def test_symlink_skipped(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            target = root / "target.py"
            target.write_text("print('hello')")
            link = root / "link.py"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                pytest.skip("Symlinks not supported")
            
            info = get_file_info(link, root, [], [])
            assert info["selected"] is False
            assert info["reason"] == "symlink"
    
    def test_hard_excluded_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            excluded_dir = root / ".git"
            excluded_dir.mkdir()
            test_file = excluded_dir / "config"
            test_file.write_text("config")
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is False
            assert info["reason"] == "hard_excluded_dir"
    
    def test_hard_excluded_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / ".env"
            test_file.write_text("SECRET=value")
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is False
            assert info["reason"] == "hard_excluded_file"
    
    def test_disallowed_type(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "image.png"
            test_file.write_bytes(b"fake png")
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is False
            assert info["reason"] == "disallowed_type"
    
    def test_too_large(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "large.py"
            test_file.write_bytes(b"x" * (MAX_FILE_SIZE + 1))
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is False
            assert info["reason"] == "too_large"
    
    def test_binary_content(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "binary.py"
            test_file.write_bytes(b"print('hello')\x00")
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is False
            assert info["reason"] == "binary_content"
    
    def test_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "bad.py"
            test_file.write_bytes(b"\xff\xfe")
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is False
            assert info["reason"] == "invalid_utf8"
    
    def test_credentials_detected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "config.py"
            test_file.write_text('API_KEY = "abcdefghijklmnopqrstuvwxyz123456"')
            
            info = get_file_info(test_file, root, [], [])
            assert info["selected"] is False
            assert info["reason"].startswith("credentials:")
            assert "api_key" in info["reason"]
    
    def test_exclude_pattern(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "test.py"
            test_file.write_text("print('hello')")
            
            info = get_file_info(test_file, root, ["test.py"], [])
            assert info["selected"] is False
            assert info["reason"] == "exclude:test.py"
    
    def test_include_pattern(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            test_file = root / "main.py"
            test_file.write_text("print('hello')")
            other_file = root / "config.txt"
            other_file.write_text("config")
            
            info = get_file_info(test_file, root, [], ["*.py"])
            assert info["selected"] is True
            
            info2 = get_file_info(other_file, root, [], ["*.py"])
            assert info2["selected"] is False
            assert info2["reason"] == "include:no-match"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])