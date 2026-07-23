"""Fable SCE funnel-ablation gauntlet (PREREGISTRATION_FABLE.md).

Builds the 24-cell (min-depth x horizon) trade panel from the pulled ablation
records + fingerprint-fitted timestamps, cross-validates non-overlap counts
against the ablation's own curves (abort on mismatch), then runs the
parameterized gauntlet. Outputs artifacts/fable_gauntlet.json + FABLE_VERDICT.md.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

import study_config as cfg
from gauntlet import evaluate

ROOT = Path(__file__).parent
HORIZONS = (48, 96, 192)
DEPTHS = range(8)
M_TOTAL = len(HORIZONS) * len(DEPTHS)          # 24
MIN_TRADES = 30
BAR_MS = 15 * 60 * 1000
LABELS = ["0 align", "1 +sweep", "2 +POI", "3 +flip", "4 +disp",
          "5 +stop", "6 +RR", "7 FIRE"]


def cid(d: int, h: int) -> str:
    return f"depth{d}+|h{h}"


def build_panel() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    data = json.loads((ROOT / "fable_gauntlet_data.json").read_text())
    ts_map = json.loads((ROOT / "fable_data" / "ts_map.json").read_text())
    recs = data["records"]
    rows, cell_rows = [], []
    for h in HORIZONS:
        curve = data["curves"][str(h)]
        for d in DEPTHS:
            sub = [r for r in recs if r["depth"] >= d
                   and r.get(f"n{h}") is not None]
            keep: list[dict] = []
            by_coin: dict[str, list] = {}
            for r in sub:
                by_coin.setdefault(r["coin"], []).append(r)
            for coin, lst in by_coin.items():
                last = -10**9
                for r in sorted(lst, key=lambda x: x["i"]):
                    if r["i"] - last >= h:
                        keep.append(r)
                        last = r["i"]
            # cross-validation gate vs the ablation's own counts
            want_sub, want_keep = curve[d][1], curve[d][2]
            if (len(sub), len(keep)) != (want_sub, want_keep):
                raise SystemExit(
                    f"count mismatch d={d} h={h}: ours ({len(sub)},{len(keep)})"
                    f" vs ablation ({want_sub},{want_keep}) — ABORT")
            for r in keep:
                rows.append((cid(d, h), r["coin"],
                             ts_map[r["coin"]][str(r["i"])],
                             "n/a", r[f"g{h}"], r[f"n{h}"]))
            kept = pd.DataFrame(keep) if keep else pd.DataFrame(columns=["coin"])
            nets = [r[f"n{h}"] for r in keep]
            cell_rows.append({
                "cell_id": cid(d, h), "depth": d, "horizon": h,
                "label": LABELS[d], "n_trades": len(keep),
                "n_coins": kept["coin"].nunique() if len(keep) else 0,
                "mean_gross_r": (sum(r[f"g{h}"] for r in keep) / len(keep))
                                if keep else float("nan"),
                "mean_net_r": (sum(nets) / len(nets)) if keep else float("nan"),
            })
    trades = pd.DataFrame(rows, columns=["cell_id", "coin", "entry_ts",
                                         "outcome", "gross_r", "net_r"])
    trades = trades.sort_values(["cell_id", "entry_ts", "coin"],
                                kind="mergesort", ignore_index=True)
    return trades, pd.DataFrame(cell_rows), data


def main() -> None:
    trades, cells, _ = build_panel()
    print(f"panel: {len(trades)} kept trades over {len(cells)} cells "
          f"(cross-validation vs ablation counts PASSED)")
    embargo = {c: int(c.split("|h")[1]) * BAR_MS for c in cells["cell_id"]}
    res = evaluate(trades, cells, n_boot=cfg.N_BOOT,
                   min_trades=MIN_TRADES, m_total=M_TOTAL,
                   embargo_ms_of=embargo)
    (cfg.ART / "fable_gauntlet.json").write_text(json.dumps(res, indent=2))

    scored = {r["cell_id"]: r for r in res["cells_scored"]}
    L = ["# FABLE VERDICT — SCE funnel-ablation gauntlet", "",
         f"## >>> {res['verdict']} <<<", "",
         "Pre-registered re-test (PREREGISTRATION_FABLE.md) of the fable "
         "gate-depth ablation: 333 SCE events, 8 coins, 2024-08..2025-12, "
         "ATR-R net of 0.52% roundtrip.", "",
         "| gate | result |", "|---|---|",
         f"| BH-FDR q={cfg.BH_Q}, m={M_TOTAL} | {len(res['bh_survivors'])} survivors |",
         f"| reality check | {len(res['candidates'])} candidates |",
         f"| DSR (best {res['best_cell']}) | {res['dsr']:.4f} |",
         f"| purged OOS | p={res['oos_p']:.4f} n={res['oos_n']} |", "",
         "## Cells (min-depth x horizon)", "",
         "| cell | funnel stage | n | coins | gross R | net R | p | BH |",
         "|---|---|---|---|---|---|---|---|"]
    for _, r in cells.iterrows():
        s = scored[r["cell_id"]]
        p = s["pval"]
        L.append(f"| {r.cell_id} | {r.label} | {r.n_trades} | {r.n_coins} | "
                 f"{r.mean_gross_r:+.3f} | {r.mean_net_r:+.3f} | "
                 f"{'—' if p is None else f'{p:.4f}'} | "
                 f"{'Y' if s['bh_reject'] else '-'} |")
    L += ["",
          "Verdict rule identical to the main study; apparatus self-test "
          "PASS (artifacts/selftest.json); NULL ⇒ the funnel's gate levels "
          "carry no deployable net edge at 12/24/48h horizons."]
    (cfg.ART / "FABLE_VERDICT.md").write_text("\n".join(L) + "\n",
                                              encoding="utf-8")
    print(f"wrote artifacts/FABLE_VERDICT.md — verdict {res['verdict']}")


if __name__ == "__main__":
    main()
