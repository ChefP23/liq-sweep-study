"""Load the sce_rebuild Kraken OHLCVT panel into open-stamped ms Bars.

Source CSVs (C:\\Users\\Marcus\\sce_rebuild\\sce_rebuild\\ohlcv\\{PAIR}USD_{tf}.csv)
are close-stamped ISO-8601 UTC per the rebuild manifest. This loader converts
timestamps once to bar-OPEN epoch-ms int64 (the orb/bos-fvg convention) and
validates integrity. Gaps are allowed (thin early history); ordering must be
strictly increasing.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

TF_MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


@dataclass(frozen=True)
class Bars:
    """Column arrays; ts = bar-open epoch ms, int64, strictly increasing."""
    ts: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray

    def __len__(self) -> int:
        return len(self.ts)


def _iso_to_ms(s: str) -> int:
    return int(datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
               .replace(tzinfo=timezone.utc).timestamp() * 1000)


def load_csv(path: Path, tf: str) -> Bars:
    """Parse one close-stamped CSV -> open-stamped Bars, with integrity checks."""
    tf_ms = TF_MS[tf]
    ts_l: list[int] = []
    cols: list[list[float]] = [[], [], [], [], []]
    with open(path, newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        if header[:6] != ["ts", "open", "high", "low", "close", "volume"]:
            raise ValueError(f"{path}: unexpected header {header}")
        for row in reader:
            ts_l.append(_iso_to_ms(row[0]) - tf_ms)   # close-stamp -> open-stamp
            for i in range(5):
                cols[i].append(float(row[i + 1]))
    ts = np.asarray(ts_l, dtype=np.int64)
    o, h, l, c, v = (np.asarray(x, dtype=np.float64) for x in cols)

    if len(ts) == 0:
        raise ValueError(f"{path}: empty file")
    if not np.all(np.diff(ts) > 0):
        raise ValueError(f"{path}: timestamps not strictly monotonic increasing")
    for name, arr in (("open", o), ("high", h), ("low", l), ("close", c), ("volume", v)):
        if np.isnan(arr).any():
            raise ValueError(f"{path}: NaN in {name}")
    if np.any(o <= 0) or np.any(l <= 0):
        raise ValueError(f"{path}: non-positive prices")
    bad = (h < l) | (h < o) | (h < c) | (l > o) | (l > c)
    if bad.any():
        raise ValueError(f"{path}: OHLC inconsistency in {int(bad.sum())} bars")
    return Bars(ts, o, h, l, c, v)


def load_panel(root: Path, tf: str,
               min_bars: int = 5000) -> tuple[dict[str, Bars], dict[str, int]]:
    """Load every {PAIR}USD_{tf}.csv under root; exclude coins below min_bars.

    Returns (panel keyed by base symbol e.g. 'ETH', excluded {symbol: n_bars}).
    """
    panel: dict[str, Bars] = {}
    excluded: dict[str, int] = {}
    for path in sorted(Path(root).glob(f"*USD_{tf}.csv")):
        sym = path.name[: -len(f"USD_{tf}.csv")]
        bars = load_csv(path, tf)
        if len(bars) < min_bars:
            excluded[sym] = len(bars)
        else:
            panel[sym] = bars
    return panel, excluded


def rollup_violations(lo: Bars, hi: Bars, factor: int) -> int:
    """Count HTF bars whose OHLCV disagrees with the LTF bars they cover.

    HTF bars with incomplete LTF coverage (gaps) are skipped — only fully
    covered HTF bars are checked. Used as a data-integrity spot check.
    """
    if len(lo) < 2:
        return 0
    tf_lo = int(np.min(np.diff(lo.ts)))   # gapped data: min diff = true LTF step
    viol = 0
    lo_idx = {int(t): i for i, t in enumerate(lo.ts)}
    for j in range(len(hi)):
        start = int(hi.ts[j])
        members = [lo_idx.get(start + k * tf_lo) for k in range(factor)]
        if any(m is None for m in members):
            continue                     # gap under this HTF bar — skip
        m = [i for i in members if i is not None]
        ok = (np.isclose(hi.o[j], lo.o[m[0]])
              and np.isclose(hi.c[j], lo.c[m[-1]])
              and np.isclose(hi.h[j], lo.h[m].max())
              and np.isclose(hi.l[j], lo.l[m].min()))
        if not ok:
            viol += 1
    return viol
