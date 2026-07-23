"""Make vendored modules and project root importable in tests."""
import sys
from pathlib import Path

ROOT = Path(__file__).parent
for p in (ROOT, ROOT / "vendor"):
    s = str(p)
    if s not in sys.path:
        sys.path.insert(0, s)
