"""Map fable ablation record indices -> timestamps via cost fingerprinting.

The ablation records store net = gross - cost with cost = 0.0052*close[i]/atr[i]
(ATR = SMA-14 of TR, min_periods=1) on a 760-day slice whose exact start bar is
unknowable (per-coin wall-clock cutoff). The cost value is a per-bar fingerprint:
we recompute the cost series from the pulled 15m OHLCV and find the unique offset
at which EVERY record of a coin matches its stored cost. Fails loudly otherwise.

Output: fable_data/ts_map.json {coin: {record_i: open_ts_ms}}.
"""
from __future__ import annotations

import gzip
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
# The pulled 15m OHLCV slices are Kraken vendor bars and are NOT redistributed with
# this repo. Point FABLE_DATA_DIR at a local copy to regenerate ts_map.json; the
# committed ts_map.json is derived (record index -> timestamp) and needs no bars.
DATA = Path(os.environ.get("FABLE_DATA_DIR", ROOT / "fable_data"))
ROUNDTRIP_PCT = 0.0052
TF_SEC = 15 * 60
REL_TOL = 1e-6


def load_cost_series(coin: str) -> tuple[np.ndarray, np.ndarray]:
    """(open_ts_ms, cost_fingerprint) for one coin's pulled 15m slice."""
    with gzip.open(DATA / f"{coin}_15m.csv.gz", "rt") as f:
        df = pd.read_csv(f)
    open_ts = ((pd.to_datetime(df["ts"], utc=True)
                - pd.Timedelta(seconds=TF_SEC))
               .dt.as_unit("ns").astype("int64") // 10**6)
    high, low = df["high"], df["low"]
    prev_close = df["close"].shift(1)
    tr = pd.concat([(high - low), (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14, min_periods=1).mean()
    cost = ROUNDTRIP_PCT * df["close"] / atr
    return open_ts.to_numpy(), cost.to_numpy(dtype=float)


def fit_offset(recs: list[dict], cost_fp: np.ndarray) -> int:
    """Unique array offset s such that cost_fp[s + rec.i] == stored cost."""
    ref = min(recs, key=lambda r: r["i"])
    hz = next(h for h in (48, 96, 192) if ref.get(f"g{h}") is not None)
    stored = ref[f"g{hz}"] - ref[f"n{hz}"]
    cand = np.where(np.abs(cost_fp - stored) <= REL_TOL * abs(stored))[0]
    offsets = []
    for j in cand:
        s = int(j) - ref["i"]
        if s < 0:
            continue
        ok = True
        for r in recs:
            h = next((h for h in (48, 96, 192) if r.get(f"g{h}") is not None), None)
            want = r[f"g{h}"] - r[f"n{h}"]
            idx = s + r["i"]
            if idx >= len(cost_fp) or abs(cost_fp[idx] - want) > REL_TOL * abs(want):
                ok = False
                break
        if ok:
            offsets.append(s)
    if len(offsets) != 1:
        raise RuntimeError(f"offset fit failed: {len(offsets)} candidates {offsets[:5]}")
    return offsets[0]


def main() -> None:
    data = json.loads((ROOT / "fable_gauntlet_data.json").read_text())
    out: dict[str, dict[str, int]] = {}
    for coin in data["coins"]:
        recs = [r for r in data["records"] if r["coin"] == coin]
        open_ts, cost_fp = load_cost_series(coin)
        s = fit_offset(recs, cost_fp)
        out[coin] = {str(r["i"]): int(open_ts[s + r["i"]]) for r in recs}
        first = min(out[coin].values())
        last = max(out[coin].values())
        print(f"{coin}: offset={s}, {len(recs)} recs, "
              f"{pd.Timestamp(first, unit='ms', tz='UTC'):%Y-%m-%d} .. "
              f"{pd.Timestamp(last, unit='ms', tz='UTC'):%Y-%m-%d}")
    (DATA / "ts_map.json").write_text(json.dumps(out))
    print("wrote fable_data/ts_map.json")


if __name__ == "__main__":
    main()
