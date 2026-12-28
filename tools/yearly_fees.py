"""What does Momentum on an ASK cost in commission per year, at different account sizes?

Runs the locked rules (10 shares, monthly) once on history, then prices every trade again
as if the account had been a fixed size that day, so growth does not distort the answer.
Usage: python -m tools.yearly_fees [START]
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
from app.sim_broker import SimBroker

start = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2016, 1, 4)
cfg = load_settings("config.yaml", {m.key for m in MODELS})
model = next(m for m in MODELS if m.key == "momentum_ask")
instruments, tickers, _, ask_ok = load_universe("config/universe.csv")
prov = YahooProvider(period=f"{start.year - 2}-06-01", workers=6)
bars = prov.history({s: t for s, t in tickers.items() if s in ask_ok})
fx = prov.fx({instruments[s].currency for s in bars}, "NOK")
bars = {s: b for s, b in bars.items() if instruments[s].currency in fx and len(b)}
instruments = {s: instruments[s] for s in bars}
fxs, cache = {s: fx[i.currency] for s, i in instruments.items()}, {}


def liquid(day):
    key = (day.year, day.month)
    if key not in cache:
        cache[key] = liquid_symbols({s: b.loc[:day] for s, b in bars.items() if b.index[0] <= day}, fxs,
                                    min_turnover=cfg.min_turnover, min_price=cfg.min_price)
    return cache[key]


pf = Portfolio(cash=1_000_000)
br = SimBroker(pf, cfg.ask_costs)
rows = run_engine(pf, bars, instruments, fx, cfg.limits_for(model.key), br, model.strategy, start=start,
                  use_halt=False, tradable=liquid, apply_splits=False)
eq = pd.DataFrame(rows).set_index("date")["equity"]
t = pd.DataFrame(br.trades)
t = t[t["side"].isin(["BUY", "SELL"])].copy()
t["part"] = t["qty"] * t["price"] * t["fx"] / t["date"].map(eq)
t["year"] = t["date"].str[:4]
t = t[t["date"].str[:7] > start.isoformat()[:7]]          # leave out the first purchase
c, years = cfg.ask_costs, len(eq) / 252
foreign = t["currency"] != "NOK"
print(f"[fees] {start} to {eq.index[-1]}: {len(t) / years:.0f} trades per year, turnover "
      f"{t['part'].sum() / years:.0%} of the account per year, foreign share {foreign.mean():.0%}")
print("[fees] trades by year:", t.groupby("year").size().to_dict())
for size in (50_000, 100_000, 250_000, 500_000, 1_000_000, 1_200_000, 2_400_000):
    v = t["part"] * size
    com = (v * c.commission_rate).clip(lower=c.min_commission)
    by = com.groupby(t["year"]).sum()
    cur = (v[foreign] * c.fx_spread).sum()
    print(f"[fees] {size:>9,}: commission {com.sum() / years:7,.0f} kr/yr ({com.sum() / years / size:.2%}), "
          f"range {by.min():,.0f}-{by.max():,.0f}; currency exchange {cur / years:6,.0f} kr/yr; "
          f"total {(com.sum() + cur) / years / size:.2%}")
