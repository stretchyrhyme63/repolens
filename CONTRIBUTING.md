# Contributing to RepoLens

Thank you for considering a contribution!

## Getting Started

1. Fork the repository
2. Create a virtual environment: `python -m venv .venv && .venv\Scripts\activate`
3. Install in development mode: `pip install -e ".[dev]"`
4. Run tests: `pytest`

## Development Workflow

- Make changes in a feature branch
- Ensure all tests pass: `pytest`
- Run linting: `ruff check src tests && ruff format --check src tests`
- Add tests for new functionality
- Update documentation if needed

## Code Style

- Follow Ruff defaults (line length 100, double quotes)
- Type hints encouraged for public APIs
- No comments unless explaining non-obvious logic

## Testing

- Unit tests in `tests/` with `test_*.py` naming
- Use `tempfile.TemporaryDirectory` for filesystem tests
- Mock external dependencies (Git, network)
- Run full suite before submitting: `pytest -v`

## Pull Requests

- Keep PRs focused on a single change
- Include test results in description
- Link related issues

## Reporting Issues

- Use GitHub Issues
- Include reproduction steps
- Specify OS, Python version, Git version
- Paste relevant command output (redact secrets)