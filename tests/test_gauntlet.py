"""Unit tests for gauntlet.evaluate on constructed trade panels (fast —
the full-pipeline apparatus self-test runs inside gauntlet.py itself)."""
import numpy as np
import pandas as pd

import gauntlet as gl
import run_grid as rg
import study_config as cfg

CID_EDGE = cfg.cell_id("SWING", "CLOSE_BACK", "1h", 2.0, "long")
CID_NULL = cfg.cell_id("RANGE", "MSS", "4h", 3.0, "short")
CID_THIN = cfg.cell_id("EQHL", "TOUCH_FADE", "1d", 2.0, "long")


def mk_trades(edge_mu=0.0):
    rng = np.random.default_rng(9)
    rows = []
    t0 = 1_600_000_000_000
    for cid, mu, n in ((CID_EDGE, edge_mu, 400), (CID_NULL, 0.0, 400),
                      (CID_THIN, 2.0, 10)):          # thin: below MIN_TRADES
        for i in range(n):
            rows.append((cid, "AAA", t0 + i * 3_600_000, "target",
                         rng.normal(mu, 1.0), rng.normal(mu, 1.0)))
    df = pd.DataFrame(rows, columns=rg.TRADE_COLS)
    return df.sort_values(["cell_id", "entry_ts"], ignore_index=True)


def test_null_panel_yields_null_verdict():
    trades = mk_trades(edge_mu=0.0)
    res = gl.evaluate(trades, rg.build_cells(trades), n_boot=cfg.N_BOOT,
                      log=lambda *_: None)
    assert res["verdict"] == "NULL"
    assert res["candidates"] == []
    # thin cell stayed untestable (p NaN) but counted in m
    scored = {r["cell_id"]: r for r in res["cells_scored"]}
    assert scored[CID_THIN]["pval"] is None or np.isnan(scored[CID_THIN]["pval"] or np.nan)


def test_planted_edge_is_detected_and_oos_runs():
    trades = mk_trades(edge_mu=0.6)
    res = gl.evaluate(trades, rg.build_cells(trades), n_boot=cfg.N_BOOT,
                      log=lambda *_: None)
    assert CID_EDGE in res["bh_survivors"]
    assert CID_EDGE in res["candidates"]
    assert res["oos_n"] > 0 and res["oos_p"] < 0.05
    assert res["verdict"] in ("SIGNAL", "WEAK")


def test_thin_cell_never_survives_despite_huge_mean():
    trades = mk_trades(edge_mu=0.0)
    res = gl.evaluate(trades, rg.build_cells(trades), n_boot=cfg.N_BOOT,
                      log=lambda *_: None)
    assert CID_THIN not in res["bh_survivors"]
