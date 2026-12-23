"""Replay the price-based models from the test start and compare with what was booked.

A code change that is only a bug fix must not change days that were booked correctly.
Shares outside NOK are valued at today's FX, so models holding them differ slightly.
"""
import sys
from datetime import date

import pandas as pd

from app.data.providers import YahooProvider, liquid_symbols
from app.engine import run_engine
from app.models import MODELS
from app.portfolio import Portfolio
from app.run_daily import load_universe
from app.settings import load_settings
from app.sim_broker import Costs, SimBroker
from app.strategy import ScoreBook

cfg = load_settings("config.yaml", {m.key for m in MODELS})
start = date.fromisoformat(cfg.test_start)
instruments, tickers, _, ask_ok = load_universe("config/universe.csv")
prov = YahooProvider(period="2y")
bars = prov.history(tickers, max(date.fromisoformat(d) for d in pd.read_csv("state/momentum/equity.csv")["date"]))
fx = prov.fx({i.currency for i in instruments.values()}, "NOK")
bars = {s: b for s, b in bars.items() if instruments[s].currency in fx}
instruments = {s: i for s, i in instruments.items() if i.currency in fx}
fxs, cache = {s: fx[i.currency] for s, i in instruments.items()}, {}

def liquid(day):
    if day not in cache:
        cache[day] = liquid_symbols({s: b.loc[:day] for s, b in bars.items()}, fxs,
                                    min_turnover=cfg.min_turnover, min_price=cfg.min_price)
    return cache[day]

for m in MODELS:
    if m.scores_file or m.key in ("referanse",):
        continue
    pf = Portfolio(cash=cfg.starting_cash)
    br = SimBroker(pf, cfg.ask_costs if m.ask_only else cfg.costs)
    rows = run_engine(pf, bars, instruments, fx, cfg.limits_for(m.key), br, m.strategy, ScoreBook(),
                      start=start, use_halt=m.use_halt, apply_splits=False,
                      tradable=(lambda d: liquid(d) & ask_ok) if m.ask_only else liquid)
    new = pd.DataFrame(rows).set_index("date")["equity"]
    old = pd.read_csv(f"state/{m.key}/equity.csv").set_index("date")["equity"]
    diff = (new - old).dropna()
    worst = diff.abs().idxmax()
    ot = pd.read_csv(f"state/{m.key}/trades.csv", dtype={"symbol": str})
    a = {(t["date"], t["symbol"], t["side"]) for t in br.trades}
    b = set(zip(ot["date"], ot["symbol"], ot["side"]))
    print(f"[replay] {m.key:14s} booked {old.iloc[-1]:10.0f} replay {new.iloc[-1]:10.0f} "
          f"largest gap {diff[worst]:+.0f} on {worst}; trades only booked {sorted(b - a)[:4]} only replay {sorted(a - b)[:4]}")
