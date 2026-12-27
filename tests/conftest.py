from __future__ import annotations

from pathlib import Path
import os
import sys

# Unit tests opt into the local guest app for module import. Production is strict.
os.environ.setdefault("HD_ARCHIVE_MODE", "guest-dev")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
