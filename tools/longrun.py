"""How would 100 000 NOK have grown with 12-1 momentum, 15 shares, whole pot to new buys?

Runs from the first month with enough history up to today. Prints the end value, yearly
returns, largest fall, costs and dividends, next to equal weight and the OSEBX index.
Limits: the universe is today's listings (companies that went bust or were taken over
are missing, which flatters every result), and FX is held at today's rates.
Scope "ask" keeps only shares allowed on an aksjesparekonto, with ASK costs and foreign
dividend withholding. Every run also prints a tax estimate: ordinary account (tax on
realised gains and dividends each year) and ASK (tax only when everything is withdrawn).
Usage: python -m tools.longrun [START] [all|NOK|ask]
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
from app.strategy import BuyAndHold, MomentumRotation

START = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2011, 1, 3)
SCOPE = sys.argv[2] if len(sys.argv) > 2 else "all"
DEPOSIT = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0   # kr added at each new month

cfg = load_settings("config.yaml", {m.key for m in MODELS})
instruments, tickers, names, ask_ok = load_universe("config/universe.csv")
TAX = 0.22 * 1.72  # 37.84 %: tax on share income for individuals
if SCOPE == "NOK":
    instruments = {s: i for s, i in instruments.items() if i.currency == "NOK"}
    tickers = {s: t for s, t in tickers.items() if s in instruments}
if SCOPE == "ask":
    instruments = {s: i for s, i in instruments.items() if s in ask_ok}
    tickers = {s: t for s, t in tickers.items() if s in instruments}
COSTS = cfg.ask_costs if SCOPE == "ask" else cfg.costs
DIV_TAX = ({c: cfg.ask_foreign_dividend_withholding for c in ("SEK", "DKK", "EUR", "USD")}
           if SCOPE == "ask" else None)
provider = YahooProvider(period="2009-06-01", workers=6)
bars = provider.history(tickers)
fx = provider.fx({i.currency for i in instruments.values()}, "NOK")
instruments = {s: i for s, i in instruments.items() if i.currency in fx and s in bars}
bars = {s: df[[d >= date(2008, 1, 1) for d in df.index]] for s, df in bars.items() if s in instruments}
bars = {s: df for s, df in bars.items() if len(df)}
fx_sym = {s: fx[i.currency] for s, i in instruments.items()}
first = min(df.index[0] for df in bars.values())
print(f"{len(bars)} instruments ({SCOPE}); data from {first}; test from {START}", flush=True)
by_year = pd.Series([df.index[0].year for df in bars.values()]).value_counts().sort_index()
print("shares with data, by first year:", {int(k): int(v) for k, v in by_year.cumsum().items()}, flush=True)
gaps = {s: float(pd.Series(pd.to_datetime(list(df.index))).diff().dt.days.median()) for s, df in bars.items() if len(df) > 2}
print("median days between bars:", pd.Series(gaps).describe()[["min", "50%", "max"]].to_dict(), flush=True)

from app.engine import open_market_days
_all = [d for d in sorted({d for df in bars.values() for d in df.index}) if d >= START]
_full = open_market_days(bars, instruments, _all)
_partial = [str(d) for p, d in zip(_all, _all[1:]) if p.month != d.month and d not in _full]
print(f"months whose first day had a closed home market: {len(_partial)}: {_partial}", flush=True)

_cache = {}
def tradable(day):
    key = (day.year, day.month)
    if key not in _cache:
        past = {s: df.loc[:day] for s, df in bars.items() if df.index[0] <= day}
        _cache[key] = liquid_symbols(past, fx_sym, min_turnover=cfg.min_turnover, min_price=cfg.min_price)
    return _cache[key]


class MonthlyBuyAndHold(BuyAndHold):
    def active(self, day, prev_day, pf):
        return prev_day is None or prev_day.month != day.month


def xirr(flows):
    """Money-weighted annual return for [(Timestamp, amount)], deposits negative, end value positive."""
    t0 = flows[0][0]
    def npv(r):
        return sum(a / (1 + r) ** ((d - t0).days / 365.25) for d, a in flows)
    lo, hi = -0.9, 2.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if npv(mid) > 0 else (lo, mid)
    return mid * 100


def summarise(label, eq, dep, tr=None):
    """eq: equity per day, dep: deposit per day (same index). Returns are time-weighted, so
    deposits don't count as gains; irr is the money-weighted return on what was paid in."""
    ret = (eq - dep) / eq.shift(1) - 1
    unit = (1 + ret.fillna(0)).cumprod()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    yearly = pd.concat([pd.Series([1.0], index=[eq.index[0]]), unit.resample("YE").last()]).pct_change().dropna()
    paid = 100_000 + float(dep.sum())
    flows = [(eq.index[0], -100_000.0)] + [(d, -a) for d, a in dep.items() if a] + [(eq.index[-1], float(eq.iloc[-1]))]
    return {"label": label, "end": float(eq.iloc[-1]), "paid": paid, "irr": xirr(flows),
            "cagr": (unit.iloc[-1] ** (1 / years) - 1) * 100,
            "maxdd": float((unit / unit.cummax() - 1).min() * 100),
            "fees": float(tr["fee"].sum()) if tr is not None and len(tr) else 0.0,
            "divs": float(tr.loc[tr["side"] == "DIV", "pnl"].sum()) if tr is not None and len(tr) else 0.0,
            "years": {d.year: round(v * 100, 1) for d, v in yearly.items()}, "eq": eq,
            "trades": tr if tr is not None else pd.DataFrame()}


def run(label, strategy, costs, dividend_tax=None):
    pf = Portfolio(cash=100_000)
    broker = SimBroker(pf, costs)
    rows = run_engine(pf, bars, instruments, fx, cfg.risk, broker, strategy, start=START,
                      use_halt=False, tradable=tradable, apply_splits=False,
                      dividend_tax=dividend_tax, monthly_deposit=DEPOSIT)
    eq = pd.Series({pd.Timestamp(r["date"]): r["equity"] for r in rows})
    dep = pd.Series({pd.Timestamp(r["date"]): r.get("deposit", 0.0) for r in rows})
    out = summarise(label, eq, dep, pd.DataFrame(broker.trades))
    print(f"done {label}", flush=True)
    return out


free = Costs(commission_rate=0, min_commission=0, slippage_bps=0, min_order_value=0)
mom = run("Momentum 15, hele potten", MomentumRotation(top_n=15, spend_all_cash=True), COSTS, DIV_TAX)
ew = run("Lik vekt (uten kostnader)", MonthlyBuyAndHold(), free)

idx = provider.history({"OSEBX": "OSEBX.OL"}, closes_only=True).get("OSEBX")
osebx = None
if idx is not None:
    c = idx["close"]
    c = c[[d >= mom["eq"].index[0].date() for d in c.index]]
    if len(c) > 1:
        c.index = pd.to_datetime(list(c.index))
        units, eqs, deps, prev = 100_000 / c.iloc[0], [], [], None
        for d, px in c.items():
            a = DEPOSIT if (DEPOSIT and prev is not None and prev.month != d.month) else 0.0
            units += a / px
            eqs.append(units * px); deps.append(a); prev = d
        osebx = summarise(f"OSEBX fra {c.index[0].date()}", pd.Series(eqs, index=c.index), pd.Series(deps, index=c.index))

print()
print(f"Månedlig innskudd: {DEPOSIT:,.0f} kr")
print(f"{'variant':28s}{'sluttverdi':>14s}{'innbetalt':>12s}{'år %':>8s}{'irr %':>8s}{'maks fall':>10s}{'kurtasje':>10s}{'utbytte':>10s}")
for r in [x for x in (mom, ew, osebx) if x]:
    print(f"{r['label']:28s}{r['end']:14,.0f}{r['paid']:12,.0f}{r['cagr']:8.1f}{r['irr']:8.1f}{r['maxdd']:10.1f}{r['fees']:10,.0f}{r['divs']:10,.0f}")
for r in (mom, ew, osebx):
    if r:
        hit = r["eq"][r["eq"] >= 1_000_000]
        print(f"  {r['label']}: første dag over 1 mill.: {hit.index[0].date() if len(hit) else 'aldri'}")
print()
print("Per year, momentum:", mom["years"])
print("Per year, equal wt:", ew["years"])
t = mom["trades"]
if len(t):
    sells = t[t["side"] == "SELL"]
    print("Best sells:", sells.nlargest(5, "pnl")[["date", "symbol", "pnl"]].values.tolist())
    print("Worst sells:", sells.nsmallest(5, "pnl")[["date", "symbol", "pnl"]].values.tolist())
    print("Months:", len(mom["eq"].resample("ME").last()), "fills:", int((t["side"] != "DIV").sum()))


def taxed(r):
    """End value after tax, ordinary account vs ASK (skjermingsfradrag ignored).

    Ordinary account: each year's realised gains and dividends are taxed at year end, with
    losses carried forward. Paying tax shrinks the portfolio, so later values are scaled by
    the share kept (a fully invested strategy grows in proportion to its capital).
    ASK: nothing is taxed inside the account; the gain is taxed once when it is all withdrawn.
    """
    t = r["trades"]
    if not len(t):
        return None
    t = t.copy()
    t["year"] = pd.to_datetime(t["date"]).dt.year
    realised = t[t["side"].isin(["SELL", "DIV"])].groupby("year")["pnl"].sum()
    year_end = r["eq"].resample("YE").last()
    scale, carry, paid = 1.0, 0.0, 0.0
    for ts, eq in year_end.items():
        gain = realised.get(ts.year, 0.0) * scale + carry
        tax = max(gain, 0.0) * TAX
        carry = min(gain, 0.0)
        if ts == year_end.index[-1]:
            break  # the open year: settled below together with the final sale
        paid += tax
        scale *= (eq * scale - tax) / (eq * scale)
    end = r["end"]
    # Final year: tax on this year's realised gains, then on unrealised gains if sold today.
    open_pos_gain = end - r["paid"] - t[t["side"].isin(["SELL", "DIV"])]["pnl"].sum()
    final_ordinary = end * scale - tax - max(open_pos_gain, 0) * scale * TAX
    ask = end - max(end - r["paid"], 0) * TAX
    return {"ordinary_paid_yearly": paid, "ordinary_after_all": final_ordinary, "ask_after_withdraw": ask}


tx = taxed(mom)
if tx:
    print()
    print(f"Skatt ({TAX * 100:.2f} %), momentum, sluttverdi etter skatt hvis alt tas ut i dag:")
    print(f"  vanlig konto: {tx['ordinary_after_all']:,.0f}  (skatt betalt underveis {tx['ordinary_paid_yearly']:,.0f})")
    print(f"  ASK:          {tx['ask_after_withdraw']:,.0f}  (ingen skatt før uttak)")
    print(f"  ASK, uten uttak (står i kontoen): {mom['end']:,.0f}")
