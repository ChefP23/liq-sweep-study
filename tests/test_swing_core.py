"""
test_swing_core.py -- always-runnable determinism & correctness tests.
These lock the invariants that make Python<->Pine parity possible.
"""
import math
import random
import swing_core as sc
from swing_core import PivotKind, StructureKind


def approx(a, b, tol=1e-9):
    return abs(a - b) <= tol


# ---- pivots -------------------------------------------------------------

def test_basic_pivot_high_low():
    # bar 5 is a clean strict high; bar 11 a clean strict low (pivot_len=2)
    highs = [1, 2, 3, 4, 5, 9, 5, 4, 3, 4, 5, 3, 6, 7, 8]
    lows  = [1, 2, 3, 4, 5, 8, 5, 4, 3, 2, 1, 0, 6, 7, 8]
    piv = sc.find_pivots(highs, lows, pivot_len=2)
    highs_p = [p for p in piv if p.kind is PivotKind.HIGH]
    lows_p  = [p for p in piv if p.kind is PivotKind.LOW]
    assert any(p.pivot_bar == 5 and approx(p.price, 9) for p in highs_p)
    assert any(p.pivot_bar == 11 and approx(p.price, 0) for p in lows_p)
    # confirmation offset == pivot_len
    for p in piv:
        assert p.confirmed_at == p.pivot_bar + 2


def test_ties_produce_no_pivot():
    # flat plateau -> strict inequality fails -> no pivot
    highs = [1, 2, 5, 5, 5, 2, 1]
    lows  = [1, 2, 3, 3, 3, 2, 1]
    piv = sc.find_pivots(highs, lows, pivot_len=1)
    assert all(not (p.kind is PivotKind.HIGH and 2 <= p.pivot_bar <= 4) for p in piv)


def test_no_repaint_prefix_stability():
    # a confirmed pivot must never change when more future bars arrive
    random.seed(7)
    highs = [random.uniform(0, 100) for _ in range(400)]
    lows  = [h - random.uniform(0.1, 5) for h in highs]
    full = sc.find_pivots(highs, lows, pivot_len=5)
    # every pivot confirmed at bar t must appear identically when we only
    # feed data up to t (its confirmation bar) -- i.e. no lookahead.
    for p in full:
        prefix_h = highs[: p.confirmed_at + 1]
        prefix_l = lows[: p.confirmed_at + 1]
        piv_prefix = sc.find_pivots(prefix_h, prefix_l, pivot_len=5)
        assert any(q.pivot_bar == p.pivot_bar and q.kind is p.kind
                   and approx(q.price, p.price) for q in piv_prefix), \
            f"pivot at {p.pivot_bar} repainted / not present at confirmation"


def test_determinism_repeat_runs():
    random.seed(3)
    highs = [random.uniform(0, 50) for _ in range(300)]
    lows  = [h - random.uniform(0.1, 3) for h in highs]
    r1 = sc.find_pivots(highs, lows, 5)
    r2 = sc.find_pivots(highs, lows, 5)
    assert r1 == r2


# ---- ATR ----------------------------------------------------------------

def test_atr_matches_manual_wilder():
    highs = [10, 11, 12, 11, 13, 14, 13, 15, 16, 15]
    lows  = [9, 10, 11, 10, 12, 13, 12, 14, 15, 14]
    closes= [9.5,10.5,11.5,10.5,12.5,13.5,12.5,14.5,15.5,14.5]
    a = sc.atr(highs, lows, closes, 3)
    # manual: TR then RMA(3) seeded with SMA of first 3 TRs
    tr = sc.true_range(highs, lows, closes)
    seed = sum(tr[0:3]) / 3
    expect = [float("nan"), float("nan"), seed]
    for i in range(3, len(tr)):
        expect.append((tr[i] + 2 * expect[i - 1]) / 3)
    for got, exp in zip(a[2:], expect[2:]):
        assert approx(got, exp)


# ---- OTE arithmetic -----------------------------------------------------

def test_ote_bull_band():
    leg = sc.Leg("bull", 0, 10, 100.0, 200.0, 0, 12, 100.0, True)
    o = sc.ote_zone(leg)
    assert approx(o.eq, 150.0)      # 200 - 0.5*100
    assert approx(o.f62, 138.0)     # 200 - 0.62*100
    assert approx(o.f79, 121.0)     # 200 - 0.79*100
    assert approx(o.low, 121.0) and approx(o.high, 138.0)
    assert sc.in_ote(130.0, o) and not sc.in_ote(160.0, o)
    assert sc.in_discount(140.0, o) and not sc.in_discount(160.0, o)


def test_ote_bear_band():
    leg = sc.Leg("bear", 0, 10, 200.0, 100.0, 0, 12, 100.0, True)
    o = sc.ote_zone(leg)
    assert approx(o.eq, 150.0)
    assert approx(o.f62, 162.0)     # 100 + 0.62*100
    assert approx(o.f79, 179.0)     # 100 + 0.79*100
    assert approx(o.low, 162.0) and approx(o.high, 179.0)
    assert sc.in_discount(180.0, o)          # above eq = short-eligible
    assert not sc.in_discount(140.0, o)


# ---- leg displacement filter -------------------------------------------

def test_leg_atr_filter():
    lo = sc.Pivot(PivotKind.LOW, 5, 10, 100.0)
    hi = sc.Pivot(PivotKind.HIGH, 15, 20, 130.0)
    atr_series = [1.0] * 30
    atr_series[5] = 10.0             # disp 30 vs 2*10=20 -> valid
    legs = sc.build_legs([lo, hi], atr_series, leg_atr_mult=2.0)
    assert legs[0].valid
    atr_series[5] = 20.0             # disp 30 vs 2*20=40 -> invalid
    legs = sc.build_legs([lo, hi], atr_series, leg_atr_mult=2.0)
    assert not legs[0].valid


# ---- structure ----------------------------------------------------------

def test_bos_then_choch():
    # confirmed SH=10 @bar2, SL=5 @bar2; closes break up then down
    piv = [sc.Pivot(PivotKind.HIGH, 0, 2, 10.0),
           sc.Pivot(PivotKind.LOW, 0, 2, 5.0)]
    closes = [7, 7, 7, 11, 9, 4, 4]   # break >10 at bar3 (BOS_up), <5 at bar5 (CHoCH_dn)
    events, bias = sc.structure_events(closes, piv)
    kinds = [(e.bar, e.kind) for e in events]
    assert (3, StructureKind.BOS_UP) in kinds
    assert (5, StructureKind.CHOCH_DOWN) in kinds
    assert bias == "bear"


def test_structure_uses_only_confirmed():
    # pivot confirmed at bar 5; a close breaking it at bar 3 must NOT fire
    piv = [sc.Pivot(PivotKind.HIGH, 3, 5, 10.0)]
    closes = [1, 1, 1, 11, 1, 1, 1]   # bar3 close 11 > 10 but pivot not yet confirmed
    events, _ = sc.structure_events(closes, piv)
    assert all(e.bar >= 5 for e in events)


def test_outside_bar_emits_both_pivots():
    # bar 3 is an outside bar: strict-highest high AND strict-lowest low in +-2
    highs = [10, 11, 12, 20, 12, 11, 10]
    lows  = [5,  4,  3,  1,  3,  4,  5]
    piv = sc.find_pivots(highs, lows, pivot_len=2)
    at3 = [p for p in piv if p.pivot_bar == 3]
    kinds = {p.kind for p in at3}
    assert kinds == {PivotKind.HIGH, PivotKind.LOW}, kinds   # BOTH emitted
    # deterministic order: HIGH before LOW at the same bar
    assert [p.kind for p in at3] == [PivotKind.HIGH, PivotKind.LOW]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    for fn in fns:
        fn()
        passed += 1
        print(f"  PASS  {fn.__name__}")
    print(f"\n{passed}/{len(fns)} tests passed")
