"""
swing_core.py

Deterministic, language-portable swing primitive for the ICC detector.
Pure functions only -- no I/O, no timeframe orchestration, no network.

The swing primitive here -- pivots, legs, OTE, BOS/CHoCH -- has a behavioral
mirror in swing_core.pine (proven equal via the batch-vs-streaming harness in
test_swing_parity.py). ATR mirrors Pine's built-in ta.atr; the convenience
helpers (in_ote, in_discount, swing_pass) are Python-only wrappers.
Contract: given identical OHLC input, both implementations produce
identical confirmed pivots, legs, OTE zones, and structure events.

Portability rules (do NOT violate -- they preserve Python<->Pine parity):
  - Strict inequalities for pivots; ties produce NO pivot.
  - Symmetric lookback L == R == pivot_len.
  - A pivot is confirmed only at bar (pivot_bar + pivot_len).
  - Leg displacement is SIGNED (high - low); an inverted leg is invalid.
  - A single outside bar may be BOTH a pivot high and low; emit both (H then L).
  - No path-dependent methods (no zigzag, no threshold accumulation).
  - Integer bar indices only; no timestamp math in the core.
  - ATR is Wilder/RMA, seeded by SMA -- identical to Pine ta.atr.

Defaults for this module: pivot_len=5, atr_len=14, leg_atr_mult=2.0, structure
layer ON (BOS + CHoCH). Risk params (atr_mult=1.5, rr_target=2.0) live in the
gate/detector, not here.
"""

from dataclasses import dataclass
from enum import Enum
from typing import List, Sequence, Tuple, Optional
import math

# --------------------------------------------------------------------------
# Types
# --------------------------------------------------------------------------

class PivotKind(Enum):
    HIGH = "high"
    LOW = "low"


class StructureKind(Enum):
    BOS_UP = "bos_up"
    BOS_DOWN = "bos_down"
    CHOCH_UP = "choch_up"
    CHOCH_DOWN = "choch_down"


@dataclass(frozen=True)
class Pivot:
    kind: PivotKind
    pivot_bar: int       # index i of the extreme candle
    confirmed_at: int    # i + pivot_len : first bar the pivot may be used
    price: float


@dataclass(frozen=True)
class Leg:
    direction: str       # "bull" | "bear"
    start_bar: int
    end_bar: int
    start_price: float
    end_price: float
    origin_bar: int      # bar where ATR displacement is measured (leg origin)
    confirmed_at: int    # when the terminating pivot confirmed
    displacement: float
    valid: bool          # displacement >= leg_atr_mult * ATR(origin_bar)


@dataclass(frozen=True)
class OTE:
    direction: str       # "bull" | "bear"
    eq: float            # 0.50 equilibrium (premium/discount pivot)
    f62: float
    f79: float
    low: float           # numeric band low
    high: float          # numeric band high


@dataclass(frozen=True)
class StructureEvent:
    bar: int
    kind: StructureKind
    level: float         # the confirmed pivot level that was broken


# --------------------------------------------------------------------------
# ATR (Wilder / RMA) -- mirrors Pine ta.atr exactly
# --------------------------------------------------------------------------

def true_range(highs: Sequence[float], lows: Sequence[float],
               closes: Sequence[float]) -> List[float]:
    n = len(highs)
    tr = [float("nan")] * n
    for i in range(n):
        if i == 0:
            tr[i] = highs[i] - lows[i]           # Pine ta.tr(true): first bar = h-l
        else:
            pc = closes[i - 1]
            tr[i] = max(highs[i] - lows[i], abs(highs[i] - pc), abs(lows[i] - pc))
    return tr


def rma(values: Sequence[float], length: int) -> List[float]:
    """Wilder smoothing, seeded with SMA of the first `length` values.
    Identical to Pine ta.rma."""
    n = len(values)
    out = [float("nan")] * n
    if n < length or length <= 0:
        return out
    seed = sum(values[0:length]) / length
    out[length - 1] = seed
    for i in range(length, n):
        out[i] = (values[i] + (length - 1) * out[i - 1]) / length
    return out


def atr(highs: Sequence[float], lows: Sequence[float],
        closes: Sequence[float], length: int = 14) -> List[float]:
    return rma(true_range(highs, lows, closes), length)


# --------------------------------------------------------------------------
# 1. Confirmed fractal pivots  (strict both sides, ties -> none)
# --------------------------------------------------------------------------

def find_pivots(highs: Sequence[float], lows: Sequence[float],
                pivot_len: int = 5) -> List[Pivot]:
    n = len(highs)
    L = R = pivot_len
    out: List[Pivot] = []
    for i in range(L, n - R):
        h = highs[i]
        is_high = True
        for j in range(1, L + 1):
            if not (h > highs[i - j]):
                is_high = False
                break
        if is_high:
            for j in range(1, R + 1):
                if not (h > highs[i + j]):
                    is_high = False
                    break
        if is_high:
            out.append(Pivot(PivotKind.HIGH, i, i + R, h))

        lo = lows[i]
        is_low = True
        for j in range(1, L + 1):
            if not (lo < lows[i - j]):
                is_low = False
                break
        if is_low:
            for j in range(1, R + 1):
                if not (lo < lows[i + j]):
                    is_low = False
                    break
        if is_low:
            out.append(Pivot(PivotKind.LOW, i, i + R, lo))
    # confirmed_at order == pivot_bar order (monotonic: +pivot_len constant)
    out.sort(key=lambda p: (p.pivot_bar, 0 if p.kind is PivotKind.HIGH else 1))
    return out


def alternate_pivots(pivots: List[Pivot]) -> List[Pivot]:
    """Collapse consecutive same-kind pivots to the single most-extreme one,
    yielding a strict H/L/H/L... sequence. Deterministic, path-independent."""
    reduced: List[Pivot] = []
    for p in pivots:
        if reduced and reduced[-1].kind is p.kind:
            prev = reduced[-1]
            if p.kind is PivotKind.HIGH:
                if p.price > prev.price:
                    reduced[-1] = p
            else:
                if p.price < prev.price:
                    reduced[-1] = p
        else:
            reduced.append(p)
    return reduced


# --------------------------------------------------------------------------
# 2. Legs (Indication) with ATR displacement filter
# --------------------------------------------------------------------------

def build_legs(alt_pivots: List[Pivot], atr_series: Sequence[float],
               leg_atr_mult: float = 2.0) -> List[Leg]:
    legs: List[Leg] = []
    for a, b in zip(alt_pivots, alt_pivots[1:]):
        origin = a.pivot_bar
        atr_at = atr_series[origin] if 0 <= origin < len(atr_series) else float("nan")
        if a.kind is PivotKind.LOW and b.kind is PivotKind.HIGH:
            disp = b.price - a.price
            valid = (not math.isnan(atr_at)) and disp >= leg_atr_mult * atr_at
            legs.append(Leg("bull", a.pivot_bar, b.pivot_bar, a.price, b.price,
                            origin, b.confirmed_at, disp, valid))
        elif a.kind is PivotKind.HIGH and b.kind is PivotKind.LOW:
            disp = a.price - b.price
            valid = (not math.isnan(atr_at)) and disp >= leg_atr_mult * atr_at
            legs.append(Leg("bear", a.pivot_bar, b.pivot_bar, a.price, b.price,
                            origin, b.confirmed_at, disp, valid))
    return legs


# --------------------------------------------------------------------------
# 3. OTE / fib from a leg (identical arithmetic both langs)
# --------------------------------------------------------------------------

def ote_zone(leg: Leg) -> OTE:
    if leg.direction == "bull":
        H, Lo = leg.end_price, leg.start_price
        rng = H - Lo
        eq = H - 0.50 * rng
        f62 = H - 0.62 * rng
        f79 = H - 0.79 * rng
        return OTE("bull", eq, f62, f79, min(f62, f79), max(f62, f79))
    else:
        H, Lo = leg.start_price, leg.end_price
        rng = H - Lo
        eq = H - 0.50 * rng
        f62 = Lo + 0.62 * rng
        f79 = Lo + 0.79 * rng
        return OTE("bear", eq, f62, f79, min(f62, f79), max(f62, f79))


def in_ote(price: float, ote: OTE) -> bool:
    return ote.low <= price <= ote.high


def in_discount(price: float, ote: OTE) -> bool:
    """Long-eligible when price below equilibrium; short-eligible above."""
    return price < ote.eq if ote.direction == "bull" else price > ote.eq


# --------------------------------------------------------------------------
# 4. Structure (BOS / CHoCH) -- confirmed pivots only, var-style state
# --------------------------------------------------------------------------

def structure_events(closes: Sequence[float], pivots: List[Pivot]
                     ) -> Tuple[List[StructureEvent], str]:
    events: List[StructureEvent] = []
    piv = sorted(pivots, key=lambda p: p.confirmed_at)
    last_sh: Optional[float] = None
    last_sl: Optional[float] = None
    bias = "neutral"
    pi = 0
    n = len(closes)
    for bar in range(n):
        while pi < len(piv) and piv[pi].confirmed_at <= bar:
            p = piv[pi]
            if p.kind is PivotKind.HIGH:
                last_sh = p.price
            else:
                last_sl = p.price
            pi += 1
        c = closes[bar]
        if last_sh is not None and c > last_sh:
            kind = StructureKind.CHOCH_UP if bias == "bear" else StructureKind.BOS_UP
            events.append(StructureEvent(bar, kind, last_sh))
            bias = "bull"
            last_sh = None            # consume: require a new confirmed SH to re-fire
        elif last_sl is not None and c < last_sl:
            kind = StructureKind.CHOCH_DOWN if bias == "bull" else StructureKind.BOS_DOWN
            events.append(StructureEvent(bar, kind, last_sl))
            bias = "bear"
            last_sl = None
    return events, bias


# --------------------------------------------------------------------------
# Convenience: full single-TF pass (pivots -> legs -> latest OTE -> structure)
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class SwingState:
    pivots: List[Pivot]
    alt: List[Pivot]
    legs: List[Leg]
    last_valid_leg: Optional[Leg]
    ote: Optional[OTE]
    structure: List[StructureEvent]
    bias: str


def swing_pass(highs, lows, closes, pivot_len=5, atr_len=14, leg_atr_mult=2.0
               ) -> SwingState:
    a = atr(highs, lows, closes, atr_len)
    piv = find_pivots(highs, lows, pivot_len)
    alt = alternate_pivots(piv)
    legs = build_legs(alt, a, leg_atr_mult)
    last_valid = next((L for L in reversed(legs) if L.valid), None)
    ote = ote_zone(last_valid) if last_valid else None
    events, bias = structure_events(closes, piv)
    return SwingState(piv, alt, legs, last_valid, ote, events, bias)
