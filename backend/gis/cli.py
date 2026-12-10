"""Entry shim supporting `python -m backend.gis.cli` from repository root."""

import os
import sys

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.gis.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
