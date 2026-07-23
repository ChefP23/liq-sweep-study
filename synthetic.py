"""Synthetic random-walk OHLCV panels — used by the apparatus self-test and
the grid tests. Seeded, deterministic; sce_rebuild CSV format (close-stamped ISO)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np


def write_rw_csv(path: Path, n: int = 6000, seed: int = 0,
                 t0: str = "2022-01-01T01:00:00Z") -> None:
    """Random-walk hourly OHLCV, close-stamped ISO (sce_rebuild format)."""
    rng = np.random.default_rng(seed)
    start = datetime.strptime(t0, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    o = np.roll(c, 1)
    o[0] = c[0]
    spread = np.abs(rng.normal(0, 0.005, n)) * c
    h = np.maximum(o, c) + spread
    l = np.minimum(o, c) - spread
    lines = ["ts,open,high,low,close,volume"]
    for i in range(n):
        ts = (start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines.append(f"{ts},{o[i]:.6f},{h[i]:.6f},{l[i]:.6f},{c[i]:.6f},1.0")
    path.write_text("\n".join(lines) + "\n")


def write_rw_panel(root: Path, n_coins: int = 8, n_bars: int = 8000,
                   base_seed: int = 1000) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for k in range(n_coins):
        write_rw_csv(root / f"RW{k}USD_1h.csv", n=n_bars, seed=base_seed + k)
