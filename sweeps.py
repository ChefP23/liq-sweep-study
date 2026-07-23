"""Sweep detection over causal liquidity levels.

Contract (pre-registered):
- A level is usable only on bars STRICTLY AFTER its born_at.
- Sweep = bar extreme trades STRICTLY beyond the level price.
- One-shot consume: a swept level never fires again.
- Supersession: when a newer level with the same (kind, sub, side) key
  activates, the older unswept one is retired permanently.
"""
from __future__ import annotations

from dataclasses import dataclass

from data_loader import Bars
from levels import Level


@dataclass(frozen=True)
class Sweep:
    level: Level
    swept_at: int    # bar index whose extreme traded beyond the level
    extreme: float   # that bar's high (side H) or low (side L)

    @property
    def direction(self) -> str:
        """High-sweep arms SHORT; low-sweep arms LONG."""
        return "short" if self.level.side == "H" else "long"


def detect_sweeps(bars: Bars, levels: list[Level]) -> list[Sweep]:
    pending = sorted(levels, key=lambda x: x.born_at)
    active: dict[tuple[str, str, str], Level] = {}
    out: list[Sweep] = []
    j = 0
    for i in range(len(bars)):
        while j < len(pending) and pending[j].born_at < i:
            active[pending[j].key] = pending[j]      # supersede same-key level
            j += 1
        if not active:
            continue
        hi, lo = bars.h[i], bars.l[i]
        for key in list(active):
            lvl = active[key]
            if lvl.side == "H":
                if hi > lvl.price:
                    out.append(Sweep(lvl, i, float(hi)))
                    del active[key]
            elif lo < lvl.price:
                out.append(Sweep(lvl, i, float(lo)))
                del active[key]
    return out
