"""Pre-registered study constants (PREREGISTRATION.md + DEVIATIONS.md D1)."""
from pathlib import Path

SCE = Path(r"C:\Users\Marcus\sce_rebuild\sce_rebuild\ohlcv")
ART = Path(__file__).parent / "artifacts"

# D1: per-TF minimum bars (amended pre-backtest).
MIN_BARS = {"1h": 5000, "4h": 1500, "1d": 365}

POOLS = ("SWING", "EQHL", "DAYLEVEL", "RANGE")
ENTRIES = ("CLOSE_BACK", "MSS", "TOUCH_FADE")
TFS = ("1h", "4h", "1d")
RRS = (2.0, 3.0)
DIRS = ("long", "short")

PIVOT_LEN = 5
MASTER_SEED = 20260722
N_BOOT = 2000
BH_Q = 0.10
RC_TOP_K = 10
MIN_TRADES = 50
OOS_K = 6
OOS_EMBARGO_BARS = 10


def cell_id(pool: str, entry: str, tf: str, rr: float, direction: str) -> str:
    return f"{pool}|{entry}|{tf}|rr{rr:g}|{direction}"


def all_cells() -> list[tuple[str, str, str, float, str]]:
    return [(p, e, t, r, d)
            for p in POOLS for e in ENTRIES for t in TFS
            for r in RRS for d in DIRS]


M_TOTAL = len(all_cells())          # 144 — fixed m for BH-FDR (DEVIATIONS D2:
assert M_TOTAL == 144               # prereg wrote "288" via arithmetic slip)
