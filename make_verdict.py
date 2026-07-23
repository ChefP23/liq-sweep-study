"""Phase 5: render artifacts/VERDICT.md from gauntlet.json + cells.csv."""
from __future__ import annotations

import json

import pandas as pd

import study_config as cfg


def main() -> None:
    res = json.loads((cfg.ART / "gauntlet.json").read_text())
    st = json.loads((cfg.ART / "selftest.json").read_text())
    meta = json.loads((cfg.ART / "run_meta.json").read_text())
    cells = pd.read_csv(cfg.ART / "cells.csv")
    scored = pd.DataFrame(res["cells_scored"])
    cells = cells.merge(scored[["cell_id", "pval", "sharpe", "bh_reject",
                                "rc_pass"]], on="cell_id")

    L: list[str] = []
    L.append("# VERDICT — liq-sweep-study (liquidity sweep / turtle soup)")
    L.append("")
    L.append(f"## >>> {res['verdict']} <<<")
    L.append("")
    if res["verdict"] == "NULL":
        L.append("**Deploy nothing.** No pre-registered variant of the "
                 "liquidity-sweep family survives the gauntlet net of costs.")
    else:
        L.append(f"Candidates: {', '.join(res['candidates'])} — see gate table.")
    L.append("")
    L.append("## Design (pre-registered; see PREREGISTRATION.md + DEVIATIONS.md)")
    L.append(f"- {meta['n_trades']:,} trades over "
             f"{meta['n_hypotheses']} cells (all populated: "
             f"{meta['n_nonempty_cells']}), 60-coin Kraken OHLCVT panel, "
             "TFs 1h/4h/1d")
    L.append("- Costs: 31/41 bps one-way majors/alts; net R only counts")
    L.append(f"- run_hash `{meta['run_hash'][:16]}…`, master seed "
             f"{meta['master_seed']}, determinism: see artifacts/determinism.txt")
    L.append("")
    L.append("## Gates")
    L.append(f"| gate | result |")
    L.append(f"|---|---|")
    L.append(f"| apparatus self-test (size + power, n_boot={cfg.N_BOOT}) | "
             f"{'PASS' if st['pass'] else 'FAIL'} |")
    L.append(f"| BH-FDR q={cfg.BH_Q}, m={cfg.M_TOTAL} | "
             f"{len(res['bh_survivors'])} survivors |")
    L.append(f"| reality check (top {cfg.RC_TOP_K}) | "
             f"{len(res['candidates'])} candidates |")
    dsr = res["dsr"]
    L.append(f"| DSR (best cell {res['best_cell']}) | {dsr:.4f} "
             f"{'PASS' if dsr > 0.95 else 'FAIL (<=0.95)'} |")
    L.append(f"| purged {cfg.OOS_K}-fold OOS | p={res['oos_p']:.4f}, "
             f"n={res['oos_n']}, sharpe={res['oos_sharpe']:.4f} |")
    L.append("")
    L.append("## Headline: best and worst cells by net expectancy (testable only)")
    t = cells[cells["n_trades"] >= cfg.MIN_TRADES].copy()
    t["cost_drag"] = t["mean_gross_r"] - t["mean_net_r"]
    cols = ["cell_id", "n_trades", "n_coins", "mean_gross_r", "mean_net_r",
            "cost_drag", "win_rate", "pval", "bh_reject"]
    top = t.nlargest(10, "mean_net_r")[cols]
    bot = t.nsmallest(5, "mean_net_r")[cols]
    for name, df in (("Top 10", top), ("Bottom 5", bot)):
        L.append(f"### {name}")
        L.append("| cell | n | coins | gross R | net R | drag | win% | p | BH |")
        L.append("|---|---|---|---|---|---|---|---|---|")
        for _, r in df.iterrows():
            L.append(f"| {r.cell_id} | {r.n_trades:,} | {r.n_coins} | "
                     f"{r.mean_gross_r:+.4f} | {r.mean_net_r:+.4f} | "
                     f"{r.cost_drag:.4f} | {r.win_rate:.1%} | "
                     f"{r.pval:.4f} | {'Y' if r.bh_reject else '-'} |")
        L.append("")
    L.append("## Aggregate structure")
    for dim in ("pool", "entry", "tf", "direction", "rr"):
        g = (t.groupby(dim)
             .apply(lambda x: pd.Series({
                 "n": x["n_trades"].sum(),
                 "net_R_wmean": (x["mean_net_r"] * x["n_trades"]).sum()
                                / x["n_trades"].sum()}), include_groups=False))
        L.append(f"### by {dim}")
        L.append("| " + dim + " | trades | weighted net R |")
        L.append("|---|---|---|")
        for k, r in g.iterrows():
            L.append(f"| {k} | {int(r['n']):,} | {r['net_R_wmean']:+.4f} |")
        L.append("")
    L.append("## Rule (pre-registered)")
    L.append("SIGNAL = BH ∧ reality-check ∧ OOS p<0.05 ∧ DSR>0.95; "
             "WEAK = all but DSR; else NULL. NULL ⇒ deploy nothing; no "
             "post-hoc grid extensions.")
    (cfg.ART / "VERDICT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"wrote artifacts/VERDICT.md — verdict {res['verdict']}")


if __name__ == "__main__":
    main()
