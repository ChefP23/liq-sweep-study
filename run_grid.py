"""Run the full pre-registered 288-cell grid over the panel.

Outputs (artifacts/): trades.csv (slim per-trade rows), cells.csv (per-cell
aggregates over ALL 288 cells, including empty ones), run_meta.json with a
determinism run_hash (sha256 over both CSV bodies). No RNG anywhere.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pandas as pd

import data_loader as dl
import study_config as cfg
from engine import fee_for, run_setups
from levels import all_levels
from sweeps import detect_sweeps
from vendor import swing_core as sc

TRADE_COLS = ["cell_id", "coin", "entry_ts", "outcome", "gross_r", "net_r"]


def coin_tf_rows(sym: str, bars: dl.Bars, tf: str) -> list[tuple]:
    h, l, c = bars.h.tolist(), bars.l.tolist(), bars.c.tolist()
    atr = sc.atr(h, l, c, 14)
    pivots = sc.find_pivots(h, l, cfg.PIVOT_LEN)
    events = sc.structure_events(c, pivots)[0]
    fee = fee_for(sym)
    rows: list[tuple] = []
    for pool, lvls in all_levels(bars, tf, cfg.PIVOT_LEN).items():
        sweeps = detect_sweeps(bars, lvls)
        for entry in cfg.ENTRIES:
            for d in cfg.DIRS:
                for rr in cfg.RRS:
                    cid = cfg.cell_id(pool, entry, tf, rr, d)
                    for t in run_setups(bars, sweeps, events, entry, rr, d,
                                        fee, atr):
                        rows.append((cid, sym, t.entry_ts, t.outcome,
                                     round(t.gross_r, 6), round(t.net_r, 6)))
    return rows


def build_trades(root: Path, log=print) -> pd.DataFrame:
    rows: list[tuple] = []
    for tf in cfg.TFS:
        panel, excluded = dl.load_panel(root, tf, min_bars=cfg.MIN_BARS[tf])
        log(f"[{tf}] {len(panel)} coins ({len(excluded)} excluded)")
        for k, (sym, bars) in enumerate(sorted(panel.items()), 1):
            t0 = time.time()
            n0 = len(rows)
            rows.extend(coin_tf_rows(sym, bars, tf))
            log(f"[{tf}] {k}/{len(panel)} {sym}: {len(rows) - n0} trades "
                f"({time.time() - t0:.1f}s)")
    df = pd.DataFrame(rows, columns=TRADE_COLS)
    return df.sort_values(["cell_id", "entry_ts", "coin"], kind="mergesort",
                          ignore_index=True)


def build_cells(trades: pd.DataFrame) -> pd.DataFrame:
    agg = trades.groupby("cell_id").agg(
        n_trades=("net_r", "size"), n_coins=("coin", "nunique"),
        mean_gross_r=("gross_r", "mean"), mean_net_r=("net_r", "mean"),
        std_net_r=("net_r", "std"), win_rate=("outcome", lambda s: (s == "target").mean()),
    )
    out = []
    for pool, entry, tf, rr, d in cfg.all_cells():
        cid = cfg.cell_id(pool, entry, tf, rr, d)
        row = {"cell_id": cid, "pool": pool, "entry": entry, "tf": tf,
               "rr": rr, "direction": d, "n_trades": 0, "n_coins": 0,
               "mean_gross_r": float("nan"), "mean_net_r": float("nan"),
               "std_net_r": float("nan"), "win_rate": float("nan")}
        if cid in agg.index:
            row.update(agg.loc[cid].to_dict())
            row["n_trades"] = int(row["n_trades"])
            row["n_coins"] = int(row["n_coins"])
        out.append(row)
    return pd.DataFrame(out)


def run_hash(trades: pd.DataFrame, cells: pd.DataFrame) -> str:
    hsh = hashlib.sha256()
    hsh.update(trades.to_csv(index=False).encode())
    hsh.update(cells.to_csv(index=False).encode())
    return hsh.hexdigest()


def main() -> None:
    cfg.ART.mkdir(exist_ok=True)
    t0 = time.time()
    trades = build_trades(cfg.SCE)
    cells = build_cells(trades)
    rh = run_hash(trades, cells)
    trades.to_csv(cfg.ART / "trades.csv", index=False)
    cells.to_csv(cfg.ART / "cells.csv", index=False)
    meta = {"run_hash": rh, "n_trades": int(len(trades)),
            "n_hypotheses": cfg.M_TOTAL,
            "n_nonempty_cells": int((cells["n_trades"] > 0).sum()),
            "master_seed": cfg.MASTER_SEED,
            "wall_seconds": round(time.time() - t0, 1)}
    (cfg.ART / "run_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
