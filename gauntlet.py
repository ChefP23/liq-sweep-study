"""Pre-registered statistical gauntlet (PREREGISTRATION.md, order fixed).

0. Apparatus self-test (size on a full-pipeline RW panel; power on a planted
   edge) — MUST pass before real data is evaluated.
1. Per-cell one-sided bootstrap p (seeded stationary bootstrap, n_boot=2000).
2. BH-FDR q=0.10, m=144 (D2).
3. Reality check (max-t, top 10) over BH survivors.
4. DSR (n_trials=144) on the best testable cell.
5. Purged k-fold OOS (k=6, embargo 10 bars) with per-fold selection among
   BH survivors.

Verdict: SIGNAL / WEAK / NULL per pre-registered rule.
"""
from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

import study_config as cfg
from data_loader import TF_MS
from synthetic import write_rw_panel
from vendor.dsr import deflated_sharpe
from vendor.multiplicity import _cell_seed, bh_fdr, bootstrap_pvalue, reality_check


# ------------------------------------------------------------------ stats core

def cell_sequences(trades: pd.DataFrame) -> dict[str, np.ndarray]:
    """Time-ordered pooled net-R sequence per cell (trades.csv is pre-sorted
    by cell_id, entry_ts)."""
    return {cid: g["net_r"].to_numpy()
            for cid, g in trades.groupby("cell_id", sort=True)}


def compute_pvals(cells: pd.DataFrame, seqs: dict[str, np.ndarray],
                  n_boot: int, log=print,
                  min_trades: int = cfg.MIN_TRADES,
                  m_total: int = cfg.M_TOTAL) -> pd.DataFrame:
    out = cells.copy()
    out["pval"] = np.nan
    out["sharpe"] = np.nan
    testable = 0
    for idx, row in out.iterrows():
        seq = seqs.get(row["cell_id"])
        if seq is None or len(seq) < min_trades:
            continue
        testable += 1
        sd = seq.std(ddof=1)
        out.at[idx, "sharpe"] = seq.mean() / sd if sd > 0 else 0.0
        out.at[idx, "pval"] = bootstrap_pvalue(
            seq, n_boot, _cell_seed(cfg.MASTER_SEED, row["cell_id"]))
    log(f"  testable cells: {testable}/{len(out)} (m={m_total})")
    return out


def purged_oos(trades: pd.DataFrame, cells: pd.DataFrame,
               survivor_ids: list[str], n_boot: int,
               embargo_ms_of: dict[str, int] | None = None) -> dict:
    """k time-folds over the survivors' union span; per-fold selection of the
    best-training-Sharpe survivor; OOS = concatenated fold trades of picks."""
    if embargo_ms_of is None:
        tf_of = dict(zip(cells["cell_id"], cells["tf"]))
        embargo_ms_of = {cid: cfg.OOS_EMBARGO_BARS * TF_MS[tf_of[cid]]
                         for cid in survivor_ids}
    sub = trades[trades["cell_id"].isin(survivor_ids)]
    lo, hi = int(sub["entry_ts"].min()), int(sub["entry_ts"].max()) + 1
    edges = np.linspace(lo, hi, cfg.OOS_K + 1)
    oos_parts, picks = [], []
    for f in range(cfg.OOS_K):
        a, b = edges[f], edges[f + 1]
        best_cid, best_s = None, -np.inf
        for cid in survivor_ids:
            emb = embargo_ms_of[cid]
            g = sub[sub["cell_id"] == cid]
            tr = g[(g["entry_ts"] < a - emb) | (g["entry_ts"] >= b + emb)]["net_r"]
            if len(tr) < 2:
                continue
            sd = tr.std(ddof=1)
            s = tr.mean() / sd if sd > 0 else 0.0
            if s > best_s:
                best_s, best_cid = s, cid
        picks.append(best_cid)
        if best_cid is not None:
            g = sub[sub["cell_id"] == best_cid]
            oos_parts.append(
                g[(g["entry_ts"] >= a) & (g["entry_ts"] < b)]["net_r"].to_numpy())
    oos = np.concatenate([p for p in oos_parts if len(p)]) if oos_parts else np.array([])
    if len(oos) < 2:
        return {"oos_p": float("nan"), "oos_n": int(len(oos)),
                "oos_sharpe": float("nan"), "picks": picks}
    p = bootstrap_pvalue(oos, n_boot, _cell_seed(cfg.MASTER_SEED, "oos"))
    sd = oos.std(ddof=1)
    return {"oos_p": float(p), "oos_n": int(len(oos)),
            "oos_sharpe": float(oos.mean() / sd if sd > 0 else 0.0),
            "picks": picks}


def evaluate(trades: pd.DataFrame, cells: pd.DataFrame, n_boot: int,
             log=print, min_trades: int = cfg.MIN_TRADES,
             m_total: int = cfg.M_TOTAL,
             embargo_ms_of: dict[str, int] | None = None) -> dict:
    """Steps 1-5 + verdict on one (trades, cells) panel."""
    seqs = cell_sequences(trades)
    scored = compute_pvals(cells, seqs, n_boot, log=log,
                           min_trades=min_trades, m_total=m_total)
    scored["bh_reject"] = bh_fdr(scored["pval"].to_numpy(), cfg.BH_Q, m=m_total)
    bh_ids = list(scored[scored["bh_reject"]]["cell_id"])
    log(f"  BH-FDR survivors (q={cfg.BH_Q}, m={m_total}): {len(bh_ids)}")

    ranked = scored[scored["bh_reject"]].sort_values("sharpe", ascending=False)
    top_ids = list(ranked["cell_id"].head(cfg.RC_TOP_K))
    rc = reality_check({c: seqs[c] for c in top_ids}, n_boot, cfg.MASTER_SEED)
    scored["rc_pass"] = scored["cell_id"].map(rc).fillna(False).astype(bool)
    candidates = list(scored[scored["bh_reject"] & scored["rc_pass"]]["cell_id"])
    log(f"  reality-check pass among top-{cfg.RC_TOP_K}: {len(candidates)}")

    dsr = sr0 = float("nan")
    best_cell = None
    testable = scored.dropna(subset=["sharpe"])
    if len(testable) >= 2:
        best = testable.loc[testable["sharpe"].idxmax()]
        best_cell = best["cell_id"]
        seq = seqs[best_cell]
        dsr, sr0 = deflated_sharpe(
            best_sr=float(best["sharpe"]),
            sr_var=float(testable["sharpe"].var(ddof=1)),
            n_trials=m_total, T=len(seq),
            skew=float(sps.skew(seq)),
            kurt=float(sps.kurtosis(seq, fisher=False)))
    log(f"  DSR (best={best_cell}): {dsr:.4f}")

    oos = {"oos_p": float("nan"), "oos_n": 0, "oos_sharpe": float("nan"),
           "picks": []}
    if bh_ids:
        oos = purged_oos(trades, cells, bh_ids, n_boot,
                         embargo_ms_of=embargo_ms_of)
        log(f"  purged OOS: p={oos['oos_p']:.4f} n={oos['oos_n']}")

    survives = bool(candidates) and oos["oos_p"] < 0.05
    verdict = ("SIGNAL" if survives and dsr > 0.95
               else "WEAK" if survives else "NULL")
    log(f"  >>> VERDICT: {verdict}")
    slim = scored.drop(columns=["pool", "entry", "tf", "rr", "direction"],
                       errors="ignore")
    return {"verdict": verdict, "bh_survivors": bh_ids,
            "candidates": candidates, "dsr": float(dsr), "sr0": float(sr0),
            "best_cell": best_cell, **oos,
            "cells_scored": json.loads(slim.to_json(orient="records"))}


# ------------------------------------------------------------------ self-test

def self_test(n_boot: int = cfg.N_BOOT, log=print) -> dict:
    # n_boot must match the real run: BH rank-1 threshold is q/m = 6.9e-4,
    # and the smallest achievable p is 1/(n_boot+1) — with n_boot < 1440 the
    # power test could never reject, making the self-test vacuous.
    """Size: full pipeline on an RW panel must yield NULL (0 candidates).
    Power: a planted shift on the largest cell (calibrated so that cell's NET mean
    lands at +0.3R) must be detected."""
    import run_grid as rg
    log("[self-test] building synthetic RW panel...")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        write_rw_panel(root, n_coins=8, n_bars=8000)
        trades = rg.build_trades(root, log=lambda *_: None)
    cells = rg.build_cells(trades)

    log("[self-test A] size (RW -> must be NULL)")
    res_a = evaluate(trades, cells, n_boot, log=log)
    size_pass = res_a["verdict"] == "NULL" and not res_a["candidates"]

    log("[self-test B] power (planted +0.3R mean -> must be detected)")
    biggest = cells.loc[cells["n_trades"].idxmax(), "cell_id"]
    planted = trades.copy()
    mask = planted["cell_id"] == biggest
    # shift so the planted cell's NET mean is +0.3R regardless of its base
    # mean (RW cells are cost-dragged negative; a fixed offset may not clear 0)
    planted.loc[mask, "net_r"] += 0.3 - planted.loc[mask, "net_r"].mean()
    res_b = evaluate(planted, rg.build_cells(planted), n_boot, log=log)
    power_pass = biggest in res_b["candidates"]

    ok = size_pass and power_pass
    out = {"pass": ok, "size_pass": size_pass, "power_pass": power_pass,
           "planted_cell": biggest,
           "verdict_A": res_a["verdict"], "verdict_B": res_b["verdict"]}
    log(f"[self-test] {'PASS' if ok else 'FAIL'} "
        f"(size={size_pass}, power={power_pass})")
    return out


# ------------------------------------------------------------------ main

def main() -> None:
    t0 = time.time()
    st = self_test()
    (cfg.ART / "selftest.json").write_text(json.dumps(st, indent=2))
    if not st["pass"]:
        raise SystemExit("apparatus self-test FAILED — real data not evaluated")

    print("\n[real] loading artifacts...")
    trades = pd.read_csv(cfg.ART / "trades.csv")
    cells = pd.read_csv(cfg.ART / "cells.csv")
    res = evaluate(trades, cells, cfg.N_BOOT)
    res["wall_seconds"] = round(time.time() - t0, 1)
    (cfg.ART / "gauntlet.json").write_text(json.dumps(res, indent=2))
    print(f"\nwrote artifacts/gauntlet.json ({res['wall_seconds']}s)")


if __name__ == "__main__":
    main()
