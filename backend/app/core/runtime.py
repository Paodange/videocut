"""Runtime path helpers for source and packaged execution."""

import sys
from pathlib import Path


def runtime_root() -> Path:
    """Return the directory that should contain runtime config and bundled assets.

    In a PyInstaller build this is the executable directory. In source development it is
    the repository root.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def backend_root() -> Path:
    """Return the backend source root."""
    return Path(__file__).resolve().parents[2]

