"""Compatibility entry point for running FUSE from a source checkout."""

from fuse.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
