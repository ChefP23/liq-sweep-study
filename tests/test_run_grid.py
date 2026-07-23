"""Grid runner tests on a tiny synthetic panel — enumeration + determinism."""
import numpy as np
import pytest

import run_grid as rg
import study_config as cfg
from synthetic import write_rw_csv


@pytest.mark.slow
def test_grid_enumeration_and_determinism(tmp_path):
    write_rw_csv(tmp_path / "AAAUSD_1h.csv", seed=1)
    write_rw_csv(tmp_path / "BBBUSD_1h.csv", seed=2)

    t1 = rg.build_trades(tmp_path, log=lambda *_: None)
    c1 = rg.build_cells(t1)
    t2 = rg.build_trades(tmp_path, log=lambda *_: None)
    c2 = rg.build_cells(t2)

    assert len(c1) == cfg.M_TOTAL == 144          # every cell enumerated (D2)
    assert rg.run_hash(t1, c1) == rg.run_hash(t2, c2)   # deterministic

    assert len(t1) > 0                            # RW data still produces trades
    assert set(t1["cell_id"]).issubset(set(c1["cell_id"]))
    # only 1h cells can be populated (no 4h/1d files)
    populated = c1[c1["n_trades"] > 0]
    assert (populated["tf"] == "1h").all()
    # aggregates consistent
    row = populated.iloc[0]
    sub = t1[t1["cell_id"] == row["cell_id"]]
    assert row["n_trades"] == len(sub)
    assert np.isclose(row["mean_net_r"], sub["net_r"].mean())
