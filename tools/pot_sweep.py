"""Historical test of what to do with dividends and leftover cash for 12-1 momentum (research only, nothing is saved).

Same engine, costs, universe and liquidity filter as the live models. The tradable set is
recomputed at each month start from data up to that day. Limits: the universe is today's
listings (survivorship bias), FX is held at today's rates, and Yahoo gives about 5 years,
so the first ranking is possible about a year in.
"""
import sys
from datetime import date

import pandas as pd

from app.data.providers import YahooProvider, liquid_symbols
from app.engine import run_engine
from app.models import MODELS
from app.portfolio import Portfolio
from app.report import stats
from app.run_daily import load_universe
from app.settings import load_settings
from app.sim_broker import Costs, SimBroker
from app.strategy import BuyAndHold, MomentumRotation, MomentumWithStop

START = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2023, 1, 2)
SIZES = [5, 10, 15, 20, 30]

cfg = load_settings("config.yaml", {m.key for m in MODELS})
instruments, tickers, names, _ = load_universe("config/universe.csv")
provider = YahooProvider(period="5y", workers=6)
bars = provider.history(tickers)
fx = provider.fx({i.currency for i in instruments.values()}, "NOK")
instruments = {s: i for s, i in instruments.items() if i.currency in fx and s in bars}
bars = {s: df for s, df in bars.items() if s in instruments}
fx_sym = {s: fx[i.currency] for s, i in instruments.items()}
print(f"{len(bars)} instruments, {min(df.index[0] for df in bars.values())} .. "
      f"{max(df.index[-1] for df in bars.values())}; test from {START}", flush=True)

_cache = {}
def tradable(day):
    key = (day.year, day.month)
    if key not in _cache:
        past = {s: df.loc[:day] for s, df in bars.items()}
        _cache[key] = liquid_symbols(past, fx_sym, min_turnover=cfg.min_turnover, min_price=cfg.min_price)
    return _cache[key]

def run(label, strategy, costs=cfg.costs):
    pf = Portfolio(cash=cfg.starting_cash)
    broker = SimBroker(pf, costs)
    rows = run_engine(pf, bars, instruments, fx, cfg.risk, broker, strategy, start=START,
                      use_halt=False, tradable=tradable, apply_splits=False)
    eq = pd.Series({pd.Timestamp(r["date"]): r["equity"] for r in rows})
    tr = pd.DataFrame(broker.trades)
    st = stats(eq.reset_index(drop=True), tr if len(tr) else None)
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    monthly = eq.resample("ME").last().pct_change().dropna()
    yearly = eq.resample("YE").last()
    yearly = pd.concat([pd.Series([cfg.starting_cash], index=[eq.index[0]]), yearly]).pct_change().dropna()
    stops = int((tr["reason"] == "stop hit").sum()) if len(tr) else 0
    if len(tr):
        sells = tr[tr["side"] == "SELL"].copy()
        worst = sells.nsmallest(3, "pnl")[["date", "symbol", "pnl", "reason"]].values.tolist()
        print(f"  {label}: worst sells {worst}", flush=True)
    daily = eq.pct_change().dropna()
    vol = daily.std() * 252 ** 0.5 * 100
    cash_share = float(pd.Series([r["cash"] / r["equity"] for r in rows]).mean() * 100)
    out = {"cash_share": cash_share, "vol": vol, "sharpe": (daily.mean() * 252) / (daily.std() * 252 ** 0.5) if daily.std() else 0,
           "label": label, "cagr": ((eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1) * 100,
           "maxdd": st["max_drawdown_pct"], "worst_m": monthly.min() * 100, "stops": stops,
           "fees": st["fees"], "divs": st.get("dividends", 0.0),
           "years": {d.year: round(v * 100, 1) for d, v in yearly.items()}, "monthly": monthly}
    print(f"done {label}", flush=True)
    return out

class MonthlyBuyAndHold(BuyAndHold):
    """Benchmark that adds newly tradable shares at month starts (the set changes monthly here)."""
    def active(self, day, prev_day, pf):
        return prev_day is None or prev_day.month != day.month


free = Costs(commission_rate=0, min_commission=0, slippage_bps=0, min_order_value=0)
res = [run("Lik vekt (referanse)", MonthlyBuyAndHold(), free)]
for n in (10, 20):
    res.append(run(f"{n} aksjer, fast andel", MomentumRotation(top_n=n)))
    res.append(run(f"{n} aksjer, hele potten", MomentumRotation(top_n=n, spend_all_cash=True)))

print()
print(f"{'variant':24s}{'år %':>7s}{'svingn.':>9s}{'Sharpe':>8s}{'maks fall':>11s}{'kurtasje':>10s}{'snitt kont.':>12s}  per år")
for r in res:
    print(f"{r['label']:24s}{r['cagr']:7.1f}{r['vol']:9.1f}{r['sharpe']:8.2f}{r['maxdd']:11.1f}{r['fees']:10.0f}{r['cash_share']:11.1f}%  {r['years']}")
print()
for n in (10, 20):
    a = next(r for r in res if r["label"] == f"{n} aksjer, fast andel")["monthly"]
    b = next(r for r in res if r["label"] == f"{n} aksjer, hele potten")["monthly"]
    d = (b - a).dropna()
    t = d.mean() / (d.std() / len(d) ** 0.5) if d.std() > 0 else float("nan")
    print(f"  {n} aksjer: hele potten minus fast andel {d.mean() * 100:+.2f} %/mnd  t = {t:+.2f}")
