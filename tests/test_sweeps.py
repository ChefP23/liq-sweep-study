"""Tests for sweeps.py — sweep detection, consume + supersession semantics."""
import numpy as np

import sweeps as sw
from levels import Level
from tests.test_levels import mk_bars


def test_sweep_strictly_after_born_and_strict_inequality():
    highs = [100, 100, 105, 105, 106]
    lows = [95] * 5
    b = mk_bars(highs, lows)
    lvl = Level(kind="SWING", sub="", side="H", price=105.0, born_at=1)
    out = sw.detect_sweeps(b, [lvl])
    # bar 2 h=105 not > 105; bar 3 h=105 no; bar 4 h=106 > 105 -> sweep
    assert len(out) == 1
    assert out[0].swept_at == 4 and out[0].extreme == 106.0
    assert out[0].level is lvl


def test_level_not_sweepable_on_born_bar():
    highs = [100, 200, 100]
    lows = [95] * 3
    b = mk_bars(highs, lows)
    lvl = Level(kind="SWING", sub="", side="H", price=150.0, born_at=1)
    assert sw.detect_sweeps(b, [lvl]) == []   # only bar1 exceeds; born there


def test_one_shot_consume():
    highs = [100, 100, 106, 107]
    lows = [95] * 4
    b = mk_bars(highs, lows)
    lvl = Level(kind="SWING", sub="", side="H", price=105.0, born_at=0)
    out = sw.detect_sweeps(b, [lvl])
    assert len(out) == 1 and out[0].swept_at == 2


def test_low_side_sweep():
    highs = [100] * 4
    lows = [95, 95, 89, 95]
    b = mk_bars(highs, lows)
    lvl = Level(kind="SWING", sub="", side="L", price=90.0, born_at=0)
    out = sw.detect_sweeps(b, [lvl])
    assert len(out) == 1 and out[0].swept_at == 2 and out[0].extreme == 89.0


def test_supersession_retires_older_same_key_level():
    highs = [100, 100, 100, 100, 111]
    lows = [95] * 5
    b = mk_bars(highs, lows)
    old = Level(kind="SWING", sub="", side="H", price=105.0, born_at=1)
    new = Level(kind="SWING", sub="", side="H", price=110.0, born_at=3)
    out = sw.detect_sweeps(b, [old, new])
    # bar4 h=111 exceeds both, but old was superseded by new at bar3
    assert len(out) == 1 and out[0].level is new


def test_different_keys_do_not_supersede():
    highs = [100, 100, 100, 100, 111]
    lows = [95] * 5
    b = mk_bars(highs, lows)
    a = Level(kind="SWING", sub="", side="H", price=105.0, born_at=1)
    d = Level(kind="DAYLEVEL", sub="PD", side="H", price=110.0, born_at=3)
    out = sw.detect_sweeps(b, [a, d])
    assert len(out) == 2
