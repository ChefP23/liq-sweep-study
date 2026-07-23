"""Tests for data_loader — sce_rebuild CSVs -> open-stamped ms Bars."""
from pathlib import Path

import numpy as np
import pytest

import data_loader as dl

SCE = Path(r"C:\Users\Marcus\sce_rebuild\sce_rebuild\ohlcv")


def _write_csv(path: Path, rows: list[str]) -> Path:
    path.write_text("ts,open,high,low,close,volume\n" + "\n".join(rows) + "\n")
    return path


def test_load_csv_converts_close_stamp_to_open_ms(tmp_path):
    # 1h bar close-stamped 2024-01-01T01:00:00Z -> open 2024-01-01T00:00:00Z
    p = _write_csv(tmp_path / "XUSD_1h.csv", [
        "2024-01-01T01:00:00Z,100,110,90,105,5.0",
        "2024-01-01T02:00:00Z,105,115,100,110,6.0",
    ])
    b = dl.load_csv(p, "1h")
    assert b.ts[0] == 1704067200000          # 2024-01-01T00:00:00Z in ms
    assert b.ts[1] - b.ts[0] == 3_600_000
    assert b.o[0] == 100 and b.h[0] == 110 and b.l[0] == 90 and b.c[0] == 105
    assert b.ts.dtype == np.int64


def test_load_csv_allows_gaps_but_rejects_non_monotonic(tmp_path):
    p = _write_csv(tmp_path / "XUSD_1h.csv", [
        "2024-01-01T01:00:00Z,1,2,1,2,1",
        "2024-01-01T05:00:00Z,2,3,2,3,1",      # gap: fine
    ])
    b = dl.load_csv(p, "1h")
    assert len(b.ts) == 2

    bad = _write_csv(tmp_path / "YUSD_1h.csv", [
        "2024-01-01T02:00:00Z,1,2,1,2,1",
        "2024-01-01T01:00:00Z,2,3,2,3,1",
    ])
    with pytest.raises(ValueError, match="monotonic"):
        dl.load_csv(bad, "1h")


def test_load_csv_rejects_bad_ohlc(tmp_path):
    bad = _write_csv(tmp_path / "XUSD_1h.csv", [
        "2024-01-01T01:00:00Z,100,90,110,105,1",   # high < low
    ])
    with pytest.raises(ValueError, match="OHLC"):
        dl.load_csv(bad, "1h")


def test_load_panel_excludes_thin_coins(tmp_path):
    rows = [f"2024-01-01T{h:02d}:00:00Z,1,2,1,2,1" for h in range(1, 6)]
    _write_csv(tmp_path / "AAAUSD_1h.csv", rows)
    _write_csv(tmp_path / "BBBUSD_1h.csv", rows[:2])
    panel, excluded = dl.load_panel(tmp_path, "1h", min_bars=5)
    assert "AAA" in panel and "BBB" not in panel
    assert excluded == {"BBB": 2}


def test_rollup_check_synthetic():
    # Four 1h bars roll into one 4h bar exactly
    ts1 = np.arange(4, dtype=np.int64) * 3_600_000
    b1 = dl.Bars(ts1, np.array([1., 2, 3, 4]), np.array([2., 4, 3.5, 5]),
                 np.array([0.5, 1, 2, 3]), np.array([2., 3, 3, 4.5]),
                 np.ones(4))
    b4 = dl.Bars(np.array([0], dtype=np.int64), np.array([1.]),
                 np.array([5.]), np.array([0.5]), np.array([4.5]),
                 np.array([4.]))
    viol = dl.rollup_violations(b1, b4, factor=4)
    assert viol == 0


@pytest.mark.integration
@pytest.mark.skipif(not SCE.exists(), reason="sce_rebuild panel not present")
def test_real_eth_1h_loads_open_stamped():
    b = dl.load_csv(SCE / "ETHUSD_1h.csv", "1h")
    assert len(b.ts) > 80_000                       # ~87,690 per rebuild_report
    assert np.all(np.diff(b.ts) > 0)
    assert np.all(b.ts % 3_600_000 == 0)            # open-stamped on the hour
    assert not np.isnan(b.c).any()


@pytest.mark.integration
@pytest.mark.skipif(not SCE.exists(), reason="sce_rebuild panel not present")
def test_real_eth_rollup_1h_to_4h():
    b1 = dl.load_csv(SCE / "ETHUSD_1h.csv", "1h")
    b4 = dl.load_csv(SCE / "ETHUSD_4h.csv", "4h")
    viol = dl.rollup_violations(b1, b4, factor=4)
    assert viol == 0
