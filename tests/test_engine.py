"""Tests for engine.py — entry models, exits, costs, causality."""
import numpy as np

import engine as eg
from data_loader import Bars
from levels import Level
from sweeps import Sweep
from vendor import swing_core as sc

H = 3_600_000


def mk(o, h, l, c, t0=1704067200000):
    n = len(o)
    ts = t0 + np.arange(n, dtype=np.int64) * H
    return Bars(ts, np.array(o, float), np.array(h, float),
                np.array(l, float), np.array(c, float), np.ones(n))


def flat_atr(bars, val=1.0):
    return [val] * len(bars)


def mk_sweep(price=105.0, swept_at=2, extreme=106.0, side="H"):
    lvl = Level("SWING", "", side, price, born_at=0)
    return Sweep(lvl, swept_at, extreme)


def test_close_back_short_wins_at_target():
    #        0    1    2(sweep,close back) 3    4(target hit)
    o = [100, 100, 100, 103, 103]
    h = [101, 101, 106, 104, 104]
    l = [99, 99, 99, 102, 96]
    c = [100, 100, 104, 103, 103]
    b = mk(o, h, l, c)
    sweep = mk_sweep()          # H 105 swept at bar2 extreme 106
    trades = eg.run_setups(b, [sweep], [], "CLOSE_BACK", rr=2.0,
                           direction="short", fee_frac=0.0031,
                           atr=flat_atr(b))
    assert len(trades) == 1
    t = trades[0]
    assert t.entry_i == 2 and t.entry_px == 104.0
    assert t.stop_px == 106.0 + 0.25          # extreme + 0.25*ATR(1.0)
    risk = t.stop_px - t.entry_px             # 2.25
    assert t.target_px == 104.0 - 2 * risk
    assert t.outcome == "target" and t.exit_i == 4
    assert np.isclose(t.gross_r, 2.0)
    assert t.net_r < t.gross_r                # costs subtracted


def test_close_back_next_bar_entry_and_expiry():
    # sweep bar does NOT close back inside; next bar does
    o = [100, 100, 100, 100, 100, 100]
    h = [101, 101, 106, 106, 101, 101]
    l = [99, 99, 99, 99, 99, 99]
    c = [100, 100, 105.5, 104, 100, 100]
    b = mk(o, h, l, c)
    trades = eg.run_setups(b, [mk_sweep()], [], "CLOSE_BACK", 2.0, "short",
                           0.0031, flat_atr(b))
    assert len(trades) == 1 and trades[0].entry_i == 3

    # neither sweep bar nor next closes back inside -> expired
    c2 = [100, 100, 105.5, 105.5, 100, 100]
    b2 = mk(o, h, l, c2)
    assert eg.run_setups(b2, [mk_sweep()], [], "CLOSE_BACK", 2.0, "short",
                         0.0031, flat_atr(b2)) == []


def test_stop_first_on_both_touched_bar():
    o = [100, 100, 100, 103]
    h = [101, 101, 106, 107]
    l = [99, 99, 99, 90]     # bar3 touches both stop (106.25) and target
    c = [100, 100, 104, 100]
    b = mk(o, h, l, c)
    trades = eg.run_setups(b, [mk_sweep()], [], "CLOSE_BACK", 2.0, "short",
                           0.0031, flat_atr(b))
    t = trades[0]
    assert t.outcome == "stop" and np.isclose(t.gross_r, -1.0)


def test_time_stop_exits_at_close():
    n = 26
    o = [100.0] * n
    h = [101.0] * n
    l = [99.6] * n          # stays above target 99.5 -> no target hit
    c = [100.0] * n
    h[2] = 106.0
    l[2] = 99.0
    c[2] = 104.0            # entry short @104, stop 106.25, target 99.5
    c[22] = 103.0           # 20 bars after entry bar 2 -> exit at close[22]
    b = mk(o, h, l, c)
    trades = eg.run_setups(b, [mk_sweep()], [], "CLOSE_BACK", 2.0, "short",
                           0.0031, flat_atr(b))
    t = trades[0]
    assert t.outcome == "time" and t.exit_i == 22
    assert np.isclose(t.gross_r, (104.0 - 103.0) / 2.25)


def test_unresolved_at_data_end_discarded():
    o = [100, 100, 100, 100]
    h = [101, 101, 106, 101]
    l = [99, 99, 99, 99.6]    # bar3 stays inside stop/target band
    c = [100, 100, 104, 100]
    b = mk(o, h, l, c)
    trades = eg.run_setups(b, [mk_sweep()], [], "CLOSE_BACK", 2.0, "short",
                           0.0031, flat_atr(b))
    assert trades == []       # neither stop/target/time reached before end


def test_touch_fade_fill_and_same_bar_stop():
    # fill: bar after sweep touches level again
    o = [100, 100, 100, 104, 100]
    h = [101, 101, 106, 105.5, 101]
    l = [99, 99, 99, 95, 90]
    c = [100, 100, 104, 96, 100]
    b = mk(o, h, l, c)
    trades = eg.run_setups(b, [mk_sweep()], [], "TOUCH_FADE", 2.0, "short",
                           0.0031, flat_atr(b))
    t = trades[0]
    assert t.entry_i == 3 and t.entry_px == 105.0     # limit at the level
    # risk = 106.25-105 = 1.25; target = 105-2.5 = 102.5; bar3 l=95 <= target
    assert t.outcome == "target" and t.exit_i == 3

    # same-bar stop-first: fill bar also exceeds stop
    h2 = [101, 101, 106, 107, 101]
    b2 = mk(o, h2, l, c)
    t2 = eg.run_setups(b2, [mk_sweep()], [], "TOUCH_FADE", 2.0, "short",
                       0.0031, flat_atr(b2))[0]
    assert t2.outcome == "stop" and t2.exit_i == 3

    # no touch on the bar after the sweep -> no fill
    h3 = [101, 101, 106, 103, 101]
    b3 = mk(o, h3, l, c)
    assert eg.run_setups(b3, [mk_sweep()], [], "TOUCH_FADE", 2.0, "short",
                         0.0031, flat_atr(b3)) == []


def test_mss_requires_opposing_event_in_window():
    n = 12
    o = [100.0] * n
    h = [101.0] * n
    l = [99.0] * n
    c = [100.0] * n
    h[2] = 106.0
    c[5] = 103.0             # MSS event bar close -> entry
    l[7] = 90.0              # target hit later
    b = mk(o, h, l, c)
    ev_in = [sc.StructureEvent(bar=5, kind=sc.StructureKind.CHOCH_DOWN, level=100.0)]
    trades = eg.run_setups(b, [mk_sweep()], ev_in, "MSS", 2.0, "short",
                           0.0031, flat_atr(b))
    assert len(trades) == 1 and trades[0].entry_i == 5

    ev_late = [sc.StructureEvent(bar=9, kind=sc.StructureKind.CHOCH_DOWN, level=100.0)]
    assert eg.run_setups(b, [mk_sweep()], ev_late, "MSS", 2.0, "short",
                         0.0031, flat_atr(b)) == []

    ev_wrong = [sc.StructureEvent(bar=5, kind=sc.StructureKind.BOS_UP, level=100.0)]
    assert eg.run_setups(b, [mk_sweep()], ev_wrong, "MSS", 2.0, "short",
                         0.0031, flat_atr(b)) == []


def test_long_side_mirror():
    o = [100, 100, 100, 97, 97]
    h = [101, 101, 101, 98, 104]
    l = [99, 99, 94, 96, 96]
    c = [100, 100, 96, 97, 97]
    b = mk(o, h, l, c)
    sweep = mk_sweep(price=95.0, swept_at=2, extreme=94.0, side="L")
    trades = eg.run_setups(b, [sweep], [], "CLOSE_BACK", 2.0, "long",
                           0.0031, flat_atr(b))
    t = trades[0]
    assert t.entry_i == 2 and t.entry_px == 96.0
    assert t.stop_px == 94.0 - 0.25
    assert t.outcome == "target" and t.exit_i == 4


def test_direction_filter_skips_wrong_side_sweeps():
    b = mk([100] * 4, [101, 101, 106, 101], [99] * 4, [100, 100, 104, 100])
    assert eg.run_setups(b, [mk_sweep()], [], "CLOSE_BACK", 2.0, "long",
                         0.0031, flat_atr(b)) == []


def test_appending_bars_does_not_change_earlier_trades():
    o = [100, 100, 100, 103, 103, 100, 100]
    h = [101, 101, 106, 104, 104, 101, 101]
    l = [99, 99, 99, 102, 96, 99, 99]
    c = [100, 100, 104, 103, 103, 100, 100]
    b_short = mk(o[:5], h[:5], l[:5], c[:5])
    b_long = mk(o, h, l, c)
    t1 = eg.run_setups(b_short, [mk_sweep()], [], "CLOSE_BACK", 2.0, "short",
                       0.0031, flat_atr(b_short))
    t2 = eg.run_setups(b_long, [mk_sweep()], [], "CLOSE_BACK", 2.0, "short",
                       0.0031, flat_atr(b_long))
    assert t1[0] == t2[0]
