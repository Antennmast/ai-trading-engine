"""Which shares would the momentum models swap if the month changed today? Read only.

The ranking uses the return from 252 to 21 trading days ago. On the real day those two ends
have moved on by `ahead` days, and the later end is already known, so both are shown:
the ranking as of now, and the one for the coming rebalance day (existing prices only).
Usage: python -m tools.preview_rebalance IGNORED [trading days ahead]
"""
import sys

import pandas as pd

from app.data.providers import YahooProvider, last_completed_bar_date, liquid_symbols, total_return_view
from app.models import MODELS
from app.portfolio import Portfolio
from app.run_daily import load_universe
from app.settings import load_settings

ahead = int(sys.argv[2]) if len(sys.argv) > 2 else 2
cfg = load_settings("config.yaml", {m.key for m in MODELS})
instruments, tickers, names, ask_ok = load_universe("config/universe.csv")
prov = YahooProvider(period="2y")
bars = prov.history(tickers, last_completed_bar_date())
fx = prov.fx({i.currency for i in instruments.values()}, "NOK")
bars = {s: b for s, b in bars.items() if instruments[s].currency in fx}
newest = max(b.index[-1] for b in bars.values())
liquid = liquid_symbols(bars, {s: fx[instruments[s].currency] for s in bars},
                        min_turnover=cfg.min_turnover, min_price=cfg.min_price)
closes = {s: total_return_view(b)["close"] for s, b in bars.items() if b.index[-1] == newest and len(b) > 253}
print(f"[pre] prices through {newest}; {len(liquid)} liquid shares; {ahead} trading days ahead")


def rank(shift):
    r = {s: c.iloc[-1 - 21 + shift] / c.iloc[-1 - 252 + shift] - 1 for s, c in closes.items()}
    return pd.Series(r).sort_values(ascending=False)


now, then = rank(0), rank(ahead)
for m in [m for m in MODELS if m.key.startswith("momentum")]:
    pf = Portfolio.load(f"state/{m.key}/portfolio.json", cfg.starting_cash)
    held, n = set(pf.positions), m.strategy.top_n
    ok = {s for s in now.index if (s in liquid and (not m.ask_only or s in ask_ok)) or s in held}
    tops = [[s for s in r.index if s in ok][:n + 4] for r in (now, then)]
    print(f"[pre] {m.key}: holds {sorted(held)}")
    for label, top in zip(("today", "rebalance day"), tops):
        w = set(top[:n])
        print(f"[pre]   {label:13s} sell {sorted(held - w)}  buy {[s for s in top[:n] if s not in held]}")
    r = then
    print("[pre]   ranks:", ", ".join(f"{i+1}.{s} {r[s]:+.0%}{'*' if s in held else ''}" for i, s in enumerate(tops[1])))
    print("[pre]   names:", {s: names.get(s) for s in (set(tops[0][:n]) | set(tops[1][:n])) ^ held})
