"""Main entry point for python -m repolens."""

from .cli import main

if __name__ == "__main__":
    import sys

    sys.exit(main())
