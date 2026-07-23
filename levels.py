"""The four pre-registered causal liquidity-pool generators.

Every Level's born_at is the bar index at which the level becomes known
(pivot confirmation, day/session close, leg confirmation). Sweep detection
only uses a level on bars STRICTLY AFTER born_at — causality lives in that
contract (enforced by sweeps.detect_sweeps).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from data_loader import Bars
from vendor import swing_core as sc

# DST-aware session windows, reused from ICE-TREY orb_live/orb_core.py.
SESSIONS: dict[str, dict] = {
    "NY":     {"tz": "America/New_York", "start": 9 * 60 + 30, "end": 16 * 60},
    "LONDON": {"tz": "Europe/London",    "start": 8 * 60,      "end": 16 * 60 + 30},
    "ASIA":   {"tz": "Asia/Tokyo",       "start": 9 * 60,      "end": 15 * 60},
}

DAY_MS = 86_400_000


@dataclass(frozen=True)
class Level:
    kind: str      # SWING | EQHL | DAYLEVEL | RANGE
    sub: str       # "" | "PD" | "PW" | "SES_NY" | "SES_LONDON" | "SES_ASIA"
    side: str      # "H" | "L"
    price: float
    born_at: int   # usable on bars with index > born_at

    @property
    def key(self) -> tuple[str, str, str]:
        """Supersession key: newer active level replaces older with same key."""
        return (self.kind, self.sub, self.side)


def _sorted(out: list[Level]) -> list[Level]:
    return sorted(out, key=lambda x: x.born_at)


# ---------------------------------------------------------------- SWING

def swing_levels(bars: Bars, pivot_len: int = 5) -> list[Level]:
    """Confirmed swing_core pivots; born at Pivot.confirmed_at."""
    pivots = sc.find_pivots(bars.h.tolist(), bars.l.tolist(), pivot_len)
    out = [Level("SWING", "",
                 "H" if p.kind is sc.PivotKind.HIGH else "L",
                 float(p.price), p.confirmed_at)
           for p in pivots]
    return _sorted(out)


# ---------------------------------------------------------------- EQHL

def eqhl_levels(bars: Bars, pivot_len: int = 5, atr_len: int = 14,
                tol_mult: float = 0.05) -> list[Level]:
    """>=2 consecutive same-kind pivots within tol_mult*ATR14 (at the later
    pivot's confirmation); level price = extreme of the cluster."""
    highs, lows, closes = bars.h.tolist(), bars.l.tolist(), bars.c.tolist()
    pivots = sc.find_pivots(highs, lows, pivot_len)
    atr = sc.atr(highs, lows, closes, atr_len)
    out: list[Level] = []
    for kind, side, extreme in ((sc.PivotKind.HIGH, "H", max),
                                (sc.PivotKind.LOW, "L", min)):
        cluster: list[sc.Pivot] = []
        for p in [x for x in pivots if x.kind is kind]:
            tol = tol_mult * atr[p.confirmed_at]
            if cluster and abs(p.price - cluster[-1].price) <= tol:
                cluster.append(p)
                out.append(Level("EQHL", "", side,
                                 float(extreme(x.price for x in cluster)),
                                 p.confirmed_at))
            else:
                cluster = [p]
    return _sorted(out)


# ---------------------------------------------------------------- DAYLEVEL

def _utc_day(ts_ms: int) -> int:
    return ts_ms // DAY_MS


def _iso_week(ts_ms: int) -> tuple[int, int]:
    d = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc)
    y, w, _ = d.isocalendar()
    return (y, w)


def day_levels(bars: Bars, tf: str) -> list[Level]:
    """Previous UTC-day H/L and prior ISO-week H/L (all TFs); session H/L
    (NY/London/Asia) on 1h only."""
    out: list[Level] = []
    n = len(bars)

    # ---- previous day / previous week
    for sub, key_fn in (("PD", lambda t: _utc_day(t)), ("PW", lambda t: _iso_week(t))):
        cur_key = key_fn(int(bars.ts[0]))
        hi, lo = float(bars.h[0]), float(bars.l[0])
        for i in range(1, n):
            k = key_fn(int(bars.ts[i]))
            if k != cur_key:
                out.append(Level("DAYLEVEL", sub, "H", hi, i - 1))
                out.append(Level("DAYLEVEL", sub, "L", lo, i - 1))
                cur_key, hi, lo = k, float(bars.h[i]), float(bars.l[i])
            else:
                hi = max(hi, float(bars.h[i]))
                lo = min(lo, float(bars.l[i]))

    # ---- sessions (1h only)
    if tf == "1h":
        for name, cfg in SESSIONS.items():
            tz = ZoneInfo(cfg["tz"])
            group: tuple | None = None       # (local_date, hi, lo, last_idx)
            for i in range(n):
                loc = datetime.fromtimestamp(int(bars.ts[i]) / 1000,
                                             tz=timezone.utc).astimezone(tz)
                member = cfg["start"] <= loc.hour * 60 + loc.minute < cfg["end"]
                if member and group is not None and group[0] == loc.date():
                    group = (group[0], max(group[1], float(bars.h[i])),
                             min(group[2], float(bars.l[i])), i)
                elif member:
                    if group is not None:                 # prior session completed
                        out.append(Level("DAYLEVEL", f"SES_{name}", "H",
                                         group[1], group[3]))
                        out.append(Level("DAYLEVEL", f"SES_{name}", "L",
                                         group[2], group[3]))
                    group = (loc.date(), float(bars.h[i]), float(bars.l[i]), i)
                elif group is not None:                   # session just closed
                    out.append(Level("DAYLEVEL", f"SES_{name}", "H",
                                     group[1], group[3]))
                    out.append(Level("DAYLEVEL", f"SES_{name}", "L",
                                     group[2], group[3]))
                    group = None
            # data ending mid-session: incomplete group is dropped

    return _sorted(out)


# ---------------------------------------------------------------- RANGE

def range_levels(bars: Bars, pivot_len: int = 5, atr_len: int = 14,
                 leg_atr_mult: float = 2.0) -> list[Level]:
    """Dealing-range extremes of each valid swing_core leg; born when the
    leg's terminating pivot confirms."""
    state = sc.swing_pass(bars.h.tolist(), bars.l.tolist(), bars.c.tolist(),
                          pivot_len=pivot_len, atr_len=atr_len,
                          leg_atr_mult=leg_atr_mult)
    out: list[Level] = []
    for leg in state.legs:
        if not leg.valid:
            continue
        hi = max(leg.start_price, leg.end_price)
        lo = min(leg.start_price, leg.end_price)
        out.append(Level("RANGE", "", "H", float(hi), leg.confirmed_at))
        out.append(Level("RANGE", "", "L", float(lo), leg.confirmed_at))
    return _sorted(out)


# ---------------------------------------------------------------- all pools

def all_levels(bars: Bars, tf: str, pivot_len: int = 5) -> dict[str, list[Level]]:
    """Every pool's levels for one coin/TF, keyed by pool kind."""
    return {
        "SWING": swing_levels(bars, pivot_len),
        "EQHL": eqhl_levels(bars, pivot_len),
        "DAYLEVEL": day_levels(bars, tf),
        "RANGE": range_levels(bars, pivot_len),
    }
