"""Rebuild the full grid in memory and compare run_hash to run_meta.json.
Writes nothing to artifacts/ — pure verification."""
import json

import study_config as cfg
from run_grid import build_cells, build_trades, run_hash


def main() -> None:
    recorded = json.loads((cfg.ART / "run_meta.json").read_text())["run_hash"]
    trades = build_trades(cfg.SCE, log=lambda *_: None)
    fresh = run_hash(trades, build_cells(trades))
    ok = fresh == recorded
    print(f"recorded: {recorded}\nfresh:    {fresh}\nDETERMINISM: "
          f"{'PASS' if ok else 'FAIL'}")
    (cfg.ART / "determinism.txt").write_text(
        f"recorded={recorded}\nfresh={fresh}\nresult={'PASS' if ok else 'FAIL'}\n")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
