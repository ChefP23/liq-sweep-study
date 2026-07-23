"""Tests for levels.py — the four causal liquidity-pool generators."""
import numpy as np

import levels as lv
from data_loader import Bars

H = 3_600_000  # 1h in ms


def mk_bars(highs, lows, closes=None, t0=1704067200000, tf_ms=H):
    """Open-stamped hourly Bars from high/low arrays."""
    n = len(highs)
    highs = np.asarray(highs, float)
    lows = np.asarray(lows, float)
    closes = np.asarray(closes, float) if closes is not None else (highs + lows) / 2
    opens = closes.copy()
    ts = t0 + np.arange(n, dtype=np.int64) * tf_ms
    return Bars(ts, opens, np.maximum(highs, closes), np.minimum(lows, closes),
                closes, np.ones(n))


def spike_bars(n=30, spike_at=10, spike_h=110.0, dip_at=20, dip_l=90.0):
    highs = np.full(n, 101.0)
    lows = np.full(n, 99.0)
    highs[spike_at] = spike_h
    lows[dip_at] = dip_l
    return mk_bars(highs, lows)


# ---------- SWING ----------

def test_swing_levels_born_at_confirmation():
    b = spike_bars()
    out = lv.swing_levels(b, pivot_len=5)
    hs = [x for x in out if x.side == "H"]
    ls = [x for x in out if x.side == "L"]
    assert hs and hs[0].price == 110.0 and hs[0].born_at == 15   # 10 + pivot_len
    assert ls and ls[0].price == 90.0 and ls[0].born_at == 25
    assert all(x.kind == "SWING" for x in out)


# ---------- EQHL ----------

def test_eqhl_pair_within_tolerance():
    # two pivot highs at ~same price -> EQH at the extreme of the pair
    highs = np.full(50, 101.0)
    lows = np.full(50, 99.0)
    highs[10] = 110.0
    highs[20] = 110.2   # within tol for generous tol_mult
    b = mk_bars(highs, lows)
    out = lv.eqhl_levels(b, pivot_len=5, tol_mult=5.0)   # huge tol -> must cluster
    eqh = [x for x in out if x.side == "H"]
    assert eqh, "expected an EQH cluster"
    assert eqh[-1].price == 110.2                       # extreme of cluster
    assert eqh[-1].born_at == 25                        # later pivot confirmation

    out2 = lv.eqhl_levels(b, pivot_len=5, tol_mult=1e-9)  # tiny tol -> no cluster
    assert not [x for x in out2 if x.side == "H"]


# ---------- DAYLEVEL ----------

def test_prev_day_levels():
    # 48 hourly bars = 2 full UTC days starting 2024-01-01T00:00Z
    highs = np.full(48, 100.0)
    lows = np.full(48, 95.0)
    highs[5] = 108.0     # day-1 high
    lows[7] = 90.0       # day-1 low
    b = mk_bars(highs, lows)
    out = lv.day_levels(b, tf="1h")
    pdh = [x for x in out if x.sub == "PD" and x.side == "H"]
    pdl = [x for x in out if x.sub == "PD" and x.side == "L"]
    assert pdh[0].price == 108.0 and pdh[0].born_at == 23   # last bar of day 1
    assert pdl[0].price == 90.0 and pdl[0].born_at == 23


def test_session_levels_only_on_1h_and_dst_aware():
    # 2024-01-03 (EST): NY session local 09:30-16:00 = UTC 14:30-21:00
    # hourly bars whose local open in [09:30,16:00): local 10:00..15:00 = UTC 15..20
    t0 = 1704240000000   # 2024-01-03T00:00:00Z
    highs = np.full(48, 100.0)
    lows = np.full(48, 95.0)
    highs[17] = 120.0    # UTC 17:00 open — inside NY session (EST)
    b = mk_bars(highs, lows, t0=t0)
    out = lv.day_levels(b, tf="1h")
    ny_h = [x for x in out if x.sub == "SES_NY" and x.side == "H"]
    assert ny_h and ny_h[0].price == 120.0
    assert ny_h[0].born_at == 20                         # last NY-session bar (UTC 20:00 open)

    out_4h = lv.day_levels(b, tf="4h")                   # sessions 1h-only
    assert not [x for x in out_4h if x.sub.startswith("SES_")]

    # July (EDT): same local window shifts one UTC hour earlier (UTC 14..19 opens)
    t0s = 1720051200000  # 2024-07-04T00:00:00Z
    highs2 = np.full(48, 100.0)
    lows2 = np.full(48, 95.0)
    highs2[14] = 130.0   # UTC 14:00 open — inside NY session only under EDT
    b2 = mk_bars(highs2, lows2, t0=t0s)
    out2 = lv.day_levels(b2, tf="1h")
    ny2 = [x for x in out2 if x.sub == "SES_NY" and x.side == "H"]
    assert ny2 and ny2[0].price == 130.0


# ---------- RANGE ----------

def test_range_levels_from_valid_leg():
    # pivots past ATR14 warmup (origin bar must have a real ATR value)
    b = spike_bars(n=60, spike_at=20, dip_at=40)
    out = lv.range_levels(b, pivot_len=5, leg_atr_mult=0.1)   # low mult -> leg valid
    rh = [x for x in out if x.side == "H"]
    rl = [x for x in out if x.side == "L"]
    assert rh and rh[-1].price == 110.0
    assert rl and rl[-1].price == 90.0
    assert rl[-1].born_at == 45          # leg confirmed at terminating pivot confirm


# ---------- shared invariants ----------

def test_all_generators_sorted_and_causal():
    b = spike_bars(n=60, spike_at=15, dip_at=35)
    for gen in (lambda: lv.swing_levels(b, 5),
                lambda: lv.eqhl_levels(b, 5),
                lambda: lv.day_levels(b, "1h"),
                lambda: lv.range_levels(b, 5)):
        out = gen()
        borns = [x.born_at for x in out]
        assert borns == sorted(borns)
        assert all(0 <= x.born_at < len(b) for x in out)
