"""Compatibility entry point; Clicker-Chan now launches its desktop UI."""

from .gui import main


if __name__ == "__main__":
    raise SystemExit(main())
