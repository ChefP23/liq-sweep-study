"""VPS-side Kraken PUBLIC data pull -> zip -> test. No API keys, no private
endpoints, read-only. Pulls AssetPairs (precision), OHLC (recent bars for
live/forward runs; deep history stays on your archive path), and Ticker+Depth
(spread/liquidity for P2 PairContext). Then validates the pull.

Run on the VPS:  python3 kraken_pull.py --universe universe.txt --interval 240
Self-test here:  python3 kraken_pull.py --selftest
"""
import sys, os, json, time, csv, zipfile, pathlib, datetime, urllib.request
from precision import parse_kraken_assetpairs

API = "https://api.kraken.com/0/public/"

# ---------- network (VPS only) ----------
def _get(endpoint, params=""):
    url = f"{API}{endpoint}" + (f"?{params}" if params else "")
    with urllib.request.urlopen(url, timeout=20) as r:
        raw = json.loads(r.read().decode())
    if raw.get("error"):
        raise RuntimeError(f"STOP: Kraken {endpoint} error: {raw['error']}")
    return raw["result"]

# ---------- pure transforms (unit-testable offline) ----------
OHLC_COLS = ["time","open","high","low","close","vwap","volume","count"]

def ohlc_to_rows(result, pair):
    key = next((k for k in result if k != "last"), None)
    return [dict(zip(OHLC_COLS, row)) for row in result.get(key, [])]

def pair_context(pair, ticker, depth, *, depth_levels=10, thin_spread_pct=0.5):
    t = ticker[next(iter(ticker))] if pair not in ticker else ticker[pair]
    ask, bid = float(t["a"][0]), float(t["b"][0])
    mid = (ask + bid) / 2 if (ask and bid) else 0.0
    spread_pct = round(100 * (ask - bid) / mid, 4) if mid else None
    d = depth[next(iter(depth))] if pair not in depth else depth[pair]
    bid_depth = sum(float(x[1]) for x in d["bids"][:depth_levels])
    ask_depth = sum(float(x[1]) for x in d["asks"][:depth_levels])
    return {"pair": pair, "spread_pct": spread_pct,
            "bid_depth_topN": round(bid_depth, 4), "ask_depth_topN": round(ask_depth, 4),
            "liquidity": "thin" if (spread_pct is not None and spread_pct > thin_spread_pct) else "ok"}

# ---------- pull ----------
def pull(universe, interval, outdir):
    out = pathlib.Path(outdir); (out / "ohlc").mkdir(parents=True, exist_ok=True)
    prec = parse_kraken_assetpairs({"error": [], "result": _get("AssetPairs")})
    prec = {p: prec[p] for p in universe if p in prec}
    json.dump(prec, open(out / "precision.json", "w"), indent=2, sort_keys=True)
    contexts = []
    for i, pair in enumerate(universe):
        alt = pair.replace("/", "")
        try:
            ohlc = _get("OHLC", f"pair={alt}&interval={interval}")
            rows = ohlc_to_rows(ohlc, pair)
            with open(out / "ohlc" / f"{alt}.csv", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=OHLC_COLS); w.writeheader(); w.writerows(rows)
            tick = _get("Ticker", f"pair={alt}")
            dep  = _get("Depth", f"pair={alt}&count=25")
            contexts.append(pair_context(pair, tick, dep))
        except Exception as e:
            contexts.append({"pair": pair, "error": str(e)})
        time.sleep(1.2)  # respect public rate limit
    json.dump(contexts, open(out / "pair_context.json", "w"), indent=2)
    meta = {"pulled_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "interval_min": interval, "universe_size": len(universe),
            "note": "PUBLIC data only. Deep history via archive-rebuild, not this REST pull."}
    json.dump(meta, open(out / "pull_meta.json", "w"), indent=2)
    return out

def zip_pull(outdir):
    z = f"{outdir}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in pathlib.Path(outdir).rglob("*"):
            if p.is_file(): zf.write(p, p.relative_to(pathlib.Path(outdir).parent))
    return z

# ---------- test the pull ----------
def test_pull(outdir, universe, min_bars=50):
    out = pathlib.Path(outdir); errs = []
    prec = json.load(open(out / "precision.json"))
    missing = [p for p in universe if p not in prec]
    if missing: errs.append(f"precision missing for {len(missing)} pairs: {missing[:5]}...")
    ctx = json.load(open(out / "pair_context.json"))
    ctx_err = [c["pair"] for c in ctx if "error" in c]
    if ctx_err: errs.append(f"context/pull failed for: {ctx_err}")
    thin = [c["pair"] for c in ctx if c.get("liquidity") == "thin"]
    short = []
    for p in universe:
        f = out / "ohlc" / f"{p.replace('/','')}.csv"
        if not f.exists(): errs.append(f"missing OHLC: {p}"); continue
        n = sum(1 for _ in open(f)) - 1
        if n < min_bars: short.append((p, n))
    return {"ok": not errs, "errors": errs, "thin_liquidity": thin,
            "short_history": short, "pairs_ok": len(universe) - len(ctx_err)}

# ---------- offline self-test (no network) ----------
def _selftest():
    ap = {"error": [], "result": {"SOLUSD": {"altname":"SOLUSD","wsname":"SOL/USD",
          "lot_decimals":8,"pair_decimals":2,"ordermin":"0.02"}}}
    assert parse_kraken_assetpairs(ap) == {"SOL/USD": {"lot_decimals":8,"pair_decimals":2,"ordermin":0.02}}
    ohlc = {"SOLUSD": [[1,"1","2","0.5","1.5","1.2","100","7"] for _ in range(60)], "last": 1}
    rows = ohlc_to_rows(ohlc, "SOL/USD"); assert len(rows) == 60 and rows[0]["close"] == "1.5"
    tick = {"SOLUSD": {"a":["101.0"], "b":["100.0"]}}
    dep  = {"SOLUSD": {"asks":[["101",5,0]]*10, "bids":[["100",4,0]]*10}}
    c = pair_context("SOL/USD", tick, dep)
    assert c["spread_pct"] == round(100*1/100.5, 4) and c["liquidity"] == "thin"
    # zip + integrity test on a tiny synthetic pull dir
    d = pathlib.Path("/tmp/kp_selftest"); (d/"ohlc").mkdir(parents=True, exist_ok=True)
    json.dump({"SOL/USD": {"lot_decimals":8,"ordermin":0.02}}, open(d/"precision.json","w"))
    json.dump([c], open(d/"pair_context.json","w"))
    with open(d/"ohlc"/"SOLUSD.csv","w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=OHLC_COLS); w.writeheader(); w.writerows(rows)
    z = zip_pull(str(d)); res = test_pull(str(d), ["SOL/USD"], min_bars=50)
    print("selftest transforms: OK")
    print("zip created        :", pathlib.Path(z).name)
    print("integrity test     :", json.dumps(res))

if __name__ == "__main__":
    if "--selftest" in sys.argv: _selftest(); sys.exit(0)
    uni = [l.strip() for l in open(sys.argv[sys.argv.index("--universe")+1]) if l.strip()]
    interval = int(sys.argv[sys.argv.index("--interval")+1]) if "--interval" in sys.argv else 240
    stamp = datetime.datetime.now().strftime("%Y%m%d")
    outdir = f"kraken_pull_{stamp}"
    pull(uni, interval, outdir); z = zip_pull(outdir)
    res = test_pull(outdir, uni)
    print("zip:", z); print("test:", json.dumps(res, indent=2))
