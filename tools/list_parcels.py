#!/usr/bin/env python3
"""Print parcel dir names as JSON, for the CI matrix."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ci_parcels import parcel_dirs  # noqa: E402


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    print(json.dumps([p.name for p in parcel_dirs(root)]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
