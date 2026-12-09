"""iem=>hifi (iem-to-hifi v2.2.0) package."""
from __future__ import annotations

from pathlib import Path
import sys

__version__ = "2.2.0"

_PKG_DIR = str(Path(__file__).resolve().parent)
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
