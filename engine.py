"""Entry/exit engine — turns Sweeps into Trades per pre-registered rules.

Entry models (window fixed by PREREGISTRATION.md):
- CLOSE_BACK: sweep bar or next bar closes back inside the level -> enter at
  that close.
- MSS: opposing structure event within 5 bars after the sweep -> enter at the
  event bar's close.
- TOUCH_FADE: limit at the level on the bar after the sweep bar; filled if
  that bar trades back to the level (same-bar exit checks apply, stop first).

Exits: stop = sweep extreme +/- 0.25*ATR14 beyond the extreme; target =
fixed RR from entry-vs-stop; time stop 20 bars (exit at close). Both-touched
bars resolve STOP FIRST (conservative). Trades unresolved at data end are
discarded. Costs charged per side in R: fee_frac * (entry_px + exit_px) / risk.
No RNG anywhere — the engine is deterministic by construction.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from data_loader import Bars
from sweeps import Sweep
from vendor import swing_core as sc

MSS_WINDOW = 5
TIME_STOP_BARS = 20
STOP_ATR_BUFFER = 0.25

DOWN_EVENTS = (sc.StructureKind.BOS_DOWN, sc.StructureKind.CHOCH_DOWN)
UP_EVENTS = (sc.StructureKind.BOS_UP, sc.StructureKind.CHOCH_UP)

# Pre-registered cost tiers (one-way, fraction of notional).
MAJORS = {"XBT", "ETH", "SOL", "XRP", "LTC", "ADA", "LINK", "XDG", "DOT", "AVAX"}
FEE_MAJOR = 0.0031
FEE_ALT = 0.0041


def fee_for(symbol: str) -> float:
    return FEE_MAJOR if symbol in MAJORS else FEE_ALT


@dataclass(frozen=True)
class Trade:
    entry_i: int
    entry_ts: int
    entry_px: float
    stop_px: float
    target_px: float
    exit_i: int
    exit_px: float
    outcome: str          # "target" | "stop" | "time"
    gross_r: float
    net_r: float


def _entry_for(sweep: Sweep, bars: Bars, events, model: str,
               direction: str) -> tuple[int, float] | None:
    """Resolve (entry_i, entry_px) for a sweep under one entry model."""
    s = sweep.swept_at
    price = sweep.level.price
    n = len(bars)
    if model == "CLOSE_BACK":
        for i in (s, s + 1):
            if i >= n:
                return None
            back = bars.c[i] < price if direction == "short" else bars.c[i] > price
            if back:
                return i, float(bars.c[i])
        return None
    if model == "MSS":
        wanted = DOWN_EVENTS if direction == "short" else UP_EVENTS
        for ev in events:
            if s < ev.bar <= s + MSS_WINDOW and ev.bar < n and ev.kind in wanted:
                return ev.bar, float(bars.c[ev.bar])
        return None
    if model == "TOUCH_FADE":
        i = s + 1
        if i >= n:
            return None
        touched = bars.h[i] >= price if direction == "short" else bars.l[i] <= price
        return (i, price) if touched else None
    raise ValueError(model)


def _simulate_exit(bars: Bars, entry_i: int, entry_px: float, stop_px: float,
                   target_px: float, direction: str,
                   check_entry_bar: bool) -> tuple[int, float, str] | None:
    """Walk forward; STOP FIRST on both-touched bars; time stop at close."""
    start = entry_i if check_entry_bar else entry_i + 1
    last = min(len(bars) - 1, entry_i + TIME_STOP_BARS)
    for i in range(start, last + 1):
        if direction == "short":
            if bars.h[i] >= stop_px:
                return i, stop_px, "stop"
            if bars.l[i] <= target_px:
                return i, target_px, "target"
        else:
            if bars.l[i] <= stop_px:
                return i, stop_px, "stop"
            if bars.h[i] >= target_px:
                return i, target_px, "target"
    if entry_i + TIME_STOP_BARS <= len(bars) - 1:
        i = entry_i + TIME_STOP_BARS
        return i, float(bars.c[i]), "time"
    return None                      # unresolved at data end -> discard


def run_setups(bars: Bars, sweeps: list[Sweep], events: list,
               model: str, rr: float, direction: str, fee_frac: float,
               atr: list[float]) -> list[Trade]:
    """All trades for one (coin, tf, pool, entry model, rr, direction)."""
    out: list[Trade] = []
    for sweep in sweeps:
        if sweep.direction != direction:
            continue
        a = atr[sweep.swept_at]
        if a is None or (isinstance(a, float) and math.isnan(a)):
            continue                                  # ATR warmup
        resolved = _entry_for(sweep, bars, events, model, direction)
        if resolved is None:
            continue
        entry_i, entry_px = resolved
        buf = STOP_ATR_BUFFER * a
        if direction == "short":
            stop_px = sweep.extreme + buf
            risk = stop_px - entry_px
            target_px = entry_px - rr * risk
        else:
            stop_px = sweep.extreme - buf
            risk = entry_px - stop_px
            target_px = entry_px + rr * risk
        if risk <= 0:
            continue                                  # invalid geometry
        exit_ = _simulate_exit(bars, entry_i, entry_px, stop_px, target_px,
                               direction, check_entry_bar=(model == "TOUCH_FADE"))
        if exit_ is None:
            continue
        exit_i, exit_px, outcome = exit_
        signed = (entry_px - exit_px) if direction == "short" else (exit_px - entry_px)
        gross_r = signed / risk
        cost_r = fee_frac * (entry_px + exit_px) / risk
        out.append(Trade(entry_i, int(bars.ts[entry_i]), entry_px, stop_px,
                         target_px, exit_i, exit_px, outcome,
                         gross_r, gross_r - cost_r))
    return out
