"""Phase 1 deliverable: load the full panel, write artifacts/data_integrity.md."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import data_loader as dl

SCE = Path(r"C:\Users\Marcus\sce_rebuild\sce_rebuild\ohlcv")
ART = Path(__file__).parent / "artifacts"

# Per-TF minimums per DEVIATIONS.md D1 (amended pre-backtest).
MIN_BARS = {"1h": 5000, "4h": 1500, "1d": 365}


def fmt_ms(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def main() -> None:
    lines = ["# Data integrity — sce_rebuild panel", ""]
    panels: dict[str, dict[str, dl.Bars]] = {}
    for tf in ("1h", "4h", "1d"):
        panel, excluded = dl.load_panel(SCE, tf, min_bars=MIN_BARS[tf])
        panels[tf] = panel
        lines.append(f"## TF {tf}: {len(panel)} coins loaded, "
                     f"{len(excluded)} excluded (<{MIN_BARS[tf]} bars)")
        if excluded:
            lines.append("Excluded: " +
                         ", ".join(f"{s}({n})" for s, n in sorted(excluded.items())))
        total = sum(len(b) for b in panel.values())
        spans = [(s, fmt_ms(int(b.ts[0])), fmt_ms(int(b.ts[-1])), len(b))
                 for s, b in sorted(panel.items())]
        lines.append(f"Total bars: {total:,}")
        lines.append("")
        lines.append("| coin | first | last | bars |")
        lines.append("|---|---|---|---|")
        for s, a, z, n in spans:
            lines.append(f"| {s} | {a} | {z} | {n:,} |")
        lines.append("")

    lines.append("## Rollup spot-check (1h -> 4h, all coins present in both)")
    total_viol = 0
    checked = 0
    for sym in sorted(set(panels["1h"]) & set(panels["4h"])):
        v = dl.rollup_violations(panels["1h"][sym], panels["4h"][sym], factor=4)
        total_viol += v
        checked += 1
        if v:
            lines.append(f"- {sym}: {v} violations")
    lines.append(f"Checked {checked} coins: **{total_viol} violations**")
    ART.mkdir(exist_ok=True)
    (ART / "data_integrity.md").write_text("\n".join(lines) + "\n")
    print(f"wrote artifacts/data_integrity.md — "
          f"{checked} coins rollup-checked, {total_viol} violations")


if __name__ == "__main__":
    main()
