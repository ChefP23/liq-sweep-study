"""Grid runner tests on a tiny synthetic panel — enumeration + determinism."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

import run_grid as rg
import study_config as cfg


def write_rw_csv(path, n=6000, seed=0, t0="2022-01-01T01:00:00Z"):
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


@pytest.mark.slow
def test_grid_enumeration_and_determinism(tmp_path):
    write_rw_csv(tmp_path / "AAAUSD_1h.csv", seed=1)
    write_rw_csv(tmp_path / "BBBUSD_1h.csv", seed=2)

    t1 = rg.build_trades(tmp_path, log=lambda *_: None)
    c1 = rg.build_cells(t1)
    t2 = rg.build_trades(tmp_path, log=lambda *_: None)
    c2 = rg.build_cells(t2)

    assert len(c1) == cfg.M_TOTAL == 144          # every cell enumerated (D2)
    assert rg.run_hash(t1, c1) == rg.run_hash(t2, c2)   # deterministic

    assert len(t1) > 0                            # RW data still produces trades
    assert set(t1["cell_id"]).issubset(set(c1["cell_id"]))
    # only 1h cells can be populated (no 4h/1d files)
    populated = c1[c1["n_trades"] > 0]
    assert (populated["tf"] == "1h").all()
    # aggregates consistent
    row = populated.iloc[0]
    sub = t1[t1["cell_id"] == row["cell_id"]]
    assert row["n_trades"] == len(sub)
    assert np.isclose(row["mean_net_r"], sub["net_r"].mean())
