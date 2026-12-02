"""Oslo shares ranked on both trailing dividend yield and 12-1 momentum (diagnostics only).

Yield    : dividends paid over the last 12 months / latest close.
Momentum : return from 12 months ago to 1 month ago (the standard 12-1 definition).
Only liquid shares (the robot's filter) with a yield of at least 4 % are listed.
"""
import csv

import pandas as pd

from app.data.providers import YahooProvider, liquid_symbols

uni = [r for r in csv.DictReader(open("config/universe.csv")) if r["currency"] == "NOK"]
bars = YahooProvider(period="2y").history({r["symbol"]: r["yahoo_ticker"] for r in uni})
ok = liquid_symbols(bars, {})
names = {r["symbol"]: (r["name"].title(), r["sector"], r["ask"]) for r in uni}
rows = []
for s in ok:
    df = bars[s]
    if len(df) < 260:
        continue
    last = df.index[-1]
    div12 = float(df.loc[[d > last - pd.Timedelta(days=365) for d in df.index], "dividends"].sum())
    close = float(df["close"].iloc[-1])
    mom = float(df["close"].iloc[-22] / df["close"].iloc[-253] - 1)
    rows.append((s, *names[s], div12 / close, mom))
t = pd.DataFrame(rows, columns=["symbol", "name", "sector", "ask", "yield", "mom"])
t["mom_rank"] = t["mom"].rank(pct=True)
t["yield_rank"] = t["yield"].rank(pct=True)
print(f"liquid Oslo shares with a year of history: {len(t)}; last bar {max(b.index[-1] for b in bars.values())}")
pd.set_option("display.width", 200)
sel = t[t["yield"] >= 0.04].copy()
sel["both"] = (sel["mom_rank"] + sel["yield_rank"]) / 2
sel = sel.sort_values("both", ascending=False)
print(sel.head(20).assign(**{"yield": (sel["yield"] * 100).round(1), "mom": (sel["mom"] * 100).round(0),
                             "mom_rank": (sel["mom_rank"] * 100).round(0)})[
      ["name", "sector", "ask", "yield", "mom", "mom_rank"]].to_string(index=False))
