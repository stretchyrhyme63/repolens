"""File filtering and type detection for RepoLens."""

import fnmatch
from pathlib import Path

MAX_FILE_SIZE = 256 * 1024
ALLOWED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".md",
    ".txt",
    ".rst",
    ".html",
    ".htm",
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".vue",
    ".svelte",
    ".astro",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".kts",
    ".scala",
    ".clj",
    ".cljs",
    ".cljc",
    ".hs",
    ".lhs",
    ".ml",
    ".mli",
    ".fs",
    ".fsi",
    ".fsx",
    ".vb",
    ".cs",
    ".php",
    ".rb",
    ".erb",
    ".pl",
    ".pm",
    ".t",
    ".lua",
    ".sh",
    ".bash",
    ".zsh",
    ".fish",
    ".ps1",
    ".psm1",
    ".bat",
    ".cmd",
    ".dockerfile",
    ".dockerignore",
    ".gitignore",
    ".gitattributes",
    ".editorconfig",
    ".env.example",
    ".env.sample",
    ".env.template",
    "makefile",
    "cmake",
    ".cmake",
    ".gradle",
    ".maven",
    ".sbt",
    ".cabal",
    ".nix",
    ".sql",
    ".graphql",
    ".gql",
    ".proto",
    ".thrift",
    ".avro",
    ".capnp",
    ".xml",
    ".xsd",
    ".xsl",
    ".xslt",
    ".svg",
    ".tex",
    ".bib",
    ".cls",
    ".sty",
    ".r",
    ".R",
    ".m",
    ".mm",
    ".swift",
    ".dart",
    ".zig",
    ".nim",
    ".v",
    ".vh",
    ".sv",
    ".svh",
    ".tcl",
    ".tk",
    ".exp",
    ".awk",
    ".sed",
    ".patch",
    ".diff",
}

HARD_EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".coverage",
    "htmlcov",
    "dist",
    "build",
    "target",
    ".gradle",
    ".maven",
    ".idea",
    ".vscode",
    ".vs",
    "vendor",
    "venv",
    ".venv",
    "env",
    "site-packages",
    "node_packages",
    "jspm_packages",
    "bower_components",
    ".sass-cache",
    ".parcel-cache",
    ".turbo",
    ".vercel",
    ".netlify",
    ".next",
    ".nuxt",
    ".output",
    ".cache",
    ".temp",
    "tmp",
}

HARD_EXCLUDED_FILES = {
    ".env",
    ".env.local",
    ".env.development",
    ".env.production",
    ".env.test",
    ".env.staging",
    ".env.*.local",
}

CREDENTIAL_PATTERNS = [
    (r"-----BEGIN (?:RSA |DSA |EC |OPENSSH |PGP )?PRIVATE KEY-----", "private_key"),
    (r"-----BEGIN (?:RSA |DSA |EC |OPENSSH )?PUBLIC KEY-----", "public_key"),
    (r"ssh-(?:rsa|dsa|ed25519|ecdsa) AAAA", "ssh_key"),
    (r"AKIA[0-9A-Z]{16}", "aws_key"),
    (r"gh[ps]_[0-9A-Za-z]{36}", "github_token"),
    (r"glpat-[0-9a-zA-Z\-_]{20}", "gitlab_token"),
    (r"xox[bp]-[0-9A-Za-z\-]{10,}", "slack_token"),
    (r"sk-[0-9A-Za-z]{32,}", "openai_key"),
    (r"[Aa][Pp][Ii][_-]?[Kk][Ee][Yy]\s*[:=]\s*[\"'][0-9A-Za-z\-_]{16,}[\"']", "api_key"),
    (r"[Ss][Ee][Cc][Rr][Ee][Tt]\s*[:=]\s*[\"'][0-9A-Za-z\-_]{16,}[\"']", "secret"),
    (r"[Pp][Aa][Ss][Ss][Ww][Oo][Rr][Dd]\s*[:=]\s*[\"'][^\s\"']{8,}[\"']", "password"),
    (r"[Tt][Oo][Kk][Ee][Nn]\s*[:=]\s*[\"'][0-9A-Za-z\-_]{16,}[\"']", "token"),
]


SPECIAL_FILES = {
    "makefile",
    "cmake",
    "dockerfile",
    "dockerignore",
    "gitignore",
    "gitattributes",
    "editorconfig",
    "license",
    "license.txt",
    "license.md",
    "readme",
    "readme.txt",
    "readme.md",
    "changelog",
    "changelog.txt",
    "changelog.md",
    "contributing",
    "contributing.md",
    "authors",
    "authors.txt",
    "authors.md",
}


def is_allowed_extension(path: Path) -> bool:
    """Check if file extension is in the allowed list."""
    suffix = path.suffix.lower()
    name = path.name.lower()

    if suffix in ALLOWED_EXTENSIONS:
        return True

    # Check for special files (with or without leading dot)
    name_no_dot = name.lstrip(".")
    return name_no_dot in SPECIAL_FILES


def is_hard_excluded_dir(name: str) -> bool:
    """Check if directory name is in hard exclusion list."""
    return name in HARD_EXCLUDED_DIRS


def is_hard_excluded_file(name: str) -> bool:
    """Check if file name matches hard exclusion patterns."""
    name_lower = name.lower()
    if name_lower in HARD_EXCLUDED_FILES:
        return True
    for pattern in HARD_EXCLUDED_FILES:
        if "*" in pattern and fnmatch.fnmatch(name_lower, pattern.lower()):
            return True
    return False


def _match_glob(path: str, pattern: str) -> bool:
    """Match a POSIX path against a glob pattern supporting **."""
    import re

    # Convert glob pattern to regex
    regex_parts = []
    for part in pattern.split("/"):
        if part == "**":
            regex_parts.append(".*")
        else:
            # Escape special regex chars except * and ?
            part = re.escape(part)
            part = part.replace(r"\*", "[^/]*")
            part = part.replace(r"\?", "[^/]")
            regex_parts.append(part)
    regex = "^" + "/".join(regex_parts) + "$"
    return bool(re.match(regex, path))


def should_exclude_path(
    rel_path: Path, exclude_patterns: list[str], include_patterns: list[str]
) -> tuple[bool, str | None]:
    """Check if path should be excluded based on glob patterns.

    Returns (should_exclude, reason).
    """
    path_str = str(rel_path).replace("\\", "/")

    for pattern in exclude_patterns:
        if _match_glob(path_str, pattern) or fnmatch.fnmatch(rel_path.name, pattern):
            return True, f"exclude:{pattern}"

    if include_patterns:
        matched = False
        for pattern in include_patterns:
            if _match_glob(path_str, pattern) or fnmatch.fnmatch(rel_path.name, pattern):
                matched = True
                break
        if not matched:
            return True, "include:no-match"

    return False, None


def detect_credentials(content: str) -> list[str]:
    """Detect potential credentials in file content.

    Returns list of credential categories found.
    """
    import re

    categories = []
    for pattern, category in CREDENTIAL_PATTERNS:
        if re.search(pattern, content):
            categories.append(category)
    return list(set(categories))


def is_binary_content(content: bytes) -> bool:
    """Check if content appears to be binary (contains NUL bytes)."""
    return b"\x00" in content


def is_valid_utf8(content: bytes) -> bool:
    """Check if content is valid UTF-8."""
    try:
        content.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def get_file_info(
    path: Path, root: Path, exclude_patterns: list[str], include_patterns: list[str]
) -> dict:
    """Get file information for scanning."""
    try:
        rel_path = path.relative_to(root)
    except ValueError:
        return {
            "path": str(path),
            "rel_path": str(path),
            "bytes": 0,
            "selected": False,
            "reason": "outside_root",
        }

    rel_posix = str(rel_path).replace("\\", "/")

    if path.is_symlink():
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": 0,
            "selected": False,
            "reason": "symlink",
        }

    if not path.is_file():
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": 0,
            "selected": False,
            "reason": "not_file",
        }

    try:
        stat = path.stat()
        size = stat.st_size
    except (OSError, PermissionError):
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": 0,
            "selected": False,
            "reason": "permission_error",
        }

    for part in rel_path.parts:
        if is_hard_excluded_dir(part):
            return {
                "path": rel_posix,
                "rel_path": rel_posix,
                "bytes": size,
                "selected": False,
                "reason": "hard_excluded_dir",
            }

    if is_hard_excluded_file(path.name):
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": "hard_excluded_file",
        }

    excluded, reason = should_exclude_path(rel_path, exclude_patterns, include_patterns)
    if excluded:
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": reason,
        }

    if not is_allowed_extension(path):
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": "disallowed_type",
        }

    if size > MAX_FILE_SIZE:
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": "too_large",
        }

    try:
        content = path.read_bytes()
    except (OSError, PermissionError):
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": "read_error",
        }

    if is_binary_content(content):
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": "binary_content",
        }

    if not is_valid_utf8(content):
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": "invalid_utf8",
        }

    text_content = content.decode("utf-8")
    cred_categories = detect_credentials(text_content)
    if cred_categories:
        return {
            "path": rel_posix,
            "rel_path": rel_posix,
            "bytes": size,
            "selected": False,
            "reason": f"credentials:{','.join(cred_categories)}",
        }

    return {
        "path": rel_posix,
        "rel_path": rel_posix,
        "bytes": size,
        "selected": True,
        "reason": None,
    }
