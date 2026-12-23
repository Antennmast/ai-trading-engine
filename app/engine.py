"""Daily bar engine. The same code path is used for the scheduled run and backtests.

For each new completed bar date D:
  0. apply splits and credit dividends for shares held since before the ex-date
  1. fill orders queued on the previous bar at D's open (sells first)
  2. trigger stops against D's low (gap-down fills at the open)
  3. mark to market at D's close, record equity
  4. ask the strategy for signals on bars up to D and queue orders for the next open
Decisions never use information that was not available at the time (no look-ahead),
and a date is processed at most once, so re-running the job is harmless.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date as Date
from typing import Optional

import pandas as pd

from app.data.providers import total_return_view
from app.portfolio import PendingOrder, Portfolio
from app.risk import RiskLimits, daily_loss_breached, size_position
from app.sim_broker import SimBroker
from app.strategy import Context, ScoreBook, TrendStrategy

ORDER_TTL_DAYS = 5      # queued buys expire if the symbol does not trade (sells never do)
STALE_DAYS = 10         # a held share without prices this long is closed at its last price


@dataclass(frozen=True)
class Instrument:
    symbol: str
    currency: str = "NOK"


def _d(s: str) -> Date:
    return Date.fromisoformat(s)


def open_market_days(bars: dict[str, pd.DataFrame], instruments: dict[str, Instrument],
                     all_dates: list[Date]) -> set[Date]:
    """Days when every home market traded.

    On 1 May, for example, Copenhagen is open and Oslo closed. A monthly re-rank on such a
    day would only see the open market's shares and fill the portfolio with them. A market
    counts as open when at least half as many of its shares have a bar as on its best day
    in the last ten. Markets with fewer than five shares are ignored.
    """
    counts: dict[str, Counter] = {}
    for sym, df in bars.items():
        if sym in instruments:
            counts.setdefault(instruments[sym].currency, Counter()).update(df.index)
    full = set()
    for i, day in enumerate(all_dates):
        recent = all_dates[max(i - 10, 0):i + 1]
        if all(c[day] >= 0.5 * best for c in counts.values()
               if (best := max(c[d] for d in recent)) >= 5):
            full.add(day)
    return full


def run_engine(
    pf: Portfolio,
    bars: dict[str, pd.DataFrame],          # per symbol; index = datetime.date ascending
    instruments: dict[str, Instrument],
    fx: dict[str, float],                   # currency -> base currency rate
    limits: RiskLimits,
    broker: SimBroker,
    strategy=None,
    scores: Optional[ScoreBook] = None,
    start: Optional[Date] = None,
    use_halt: bool = True,
    tradable=None,                      # symbols new buys are allowed in: a set, a function day -> set, or None (all)
    market=None,                        # index closes for market-regime rules: Series or {currency: Series}
    dividend_tax: Optional[dict] = None,   # currency -> share of dividends withheld (default none)
    apply_splits: bool = True,          # False when replaying history: Yahoo's past prices are already split-adjusted
    monthly_deposit: float = 0.0,       # cash added on the first trading day of each new month (savings tests)
) -> list[dict]:
    """Process all bar dates after pf.last_date (or `start`). Returns equity rows."""
    strategy = strategy or TrendStrategy()
    scores = scores or ScoreBook()
    for ccy in {i.currency for i in instruments.values()}:
        if ccy not in fx:
            raise KeyError(f"No FX rate for {ccy}->{pf.base_currency}")

    all_dates = sorted({d for df in bars.values() for d in df.index})
    if pf.last_date:
        dates = [d for d in all_dates if d > _d(pf.last_date)]
    elif start:
        dates = [d for d in all_dates if d >= start]
    else:
        dates = all_dates[-1:]              # first live run: start from the latest bar

    prev_day = _d(pf.last_date) if pf.last_date else None
    # Monthly models compare months between days on which they could actually decide.
    monthly = getattr(strategy, "monthly", False)
    full_days = open_market_days(bars, instruments, all_dates) if monthly else set()
    prev_full = _d(pf.last_full_date) if pf.last_full_date else prev_day

    def last_seen(sym) -> Date:
        """Newest day whose bar has already been processed for a held share."""
        return _d(pf.last_price_dates.get(sym) or pf.positions[sym].entry_date)

    # Yahoo's prices are already adjusted for every split up to now, including those on later
    # days in this batch, so the holdings are converted before the first day is processed.
    if apply_splits and dates:
        for sym in set(pf.positions) | {o.symbol for o in pf.pending}:
            df = bars.get(sym)
            if df is None or "splits" not in df.columns:
                continue
            since = last_seen(sym) if sym in pf.positions else prev_day
            for d, ratio in df.loc[df["splits"] > 0, "splits"].items():
                if (since is None or d > since) and d <= dates[-1]:
                    broker.split(sym, float(ratio))
    equity_rows: list[dict] = []
    tradable_fn = tradable if callable(tradable) else (lambda _day: tradable)
    for day in dates:
        iso = day.isoformat()
        tradable = tradable_fn(day)
        today = {s: df.loc[day] for s, df in bars.items() if day in df.index}
        deposit = monthly_deposit if (monthly_deposit and prev_day and prev_day.month != day.month) else 0.0
        pf.cash += deposit

        # 0. corporate actions on this date, before anything trades -----------
        for sym, bar in today.items():
            div = float(bar.get("dividends", 0) or 0)
            if sym in pf.positions and "dividends" in bars[sym].columns:
                # Include ex-dates on bars that Yahoo delivered after that day was booked.
                since = last_seen(sym)
                recent = bars[sym]["dividends"].loc[:day].iloc[-30:]
                div = float(sum(v for d, v in recent.items() if since < d <= day))
            elif div > 0:                       # ordered before the ex-date, bought after it
                for o in pf.pending:
                    if o.symbol == sym and o.side == "BUY" and o.stop > div:
                        o.stop = round(o.stop - div, 4)
            # a 'dividend' above half the share price is treated as bad data and ignored
            if 0 < div < 0.5 * float(bar["close"]) and sym in pf.positions:   # held before ex-date
                pos = pf.positions[sym]
                amount = broker.dividend(sym, div, fx[pos.currency], iso,
                                         (dividend_tax or {}).get(pos.currency, 0.0))
                if getattr(strategy, "reinvest_dividends", False) and amount > 0:
                    extra = round(amount / (float(bar["open"]) * fx[pos.currency] * 1.003), 4)
                    if extra > 0 and not float(extra).is_integer():
                        broker.buy(sym, extra, float(bar["open"]), pos.currency, fx[pos.currency],
                                   pos.stop, iso, "dividend reinvested")

        # 1. fill queued orders at the open --------------------------------
        still_pending: list[PendingOrder] = []
        for o in sorted(pf.pending, key=lambda o: o.side != "SELL"):
            bar = today.get(o.symbol)
            if bar is None:
                if o.side == "SELL" and o.symbol in pf.positions:
                    still_pending.append(o)
                elif o.side == "BUY" and (day - _d(o.created)).days <= ORDER_TTL_DAYS:
                    still_pending.append(o)
                continue
            inst = instruments[o.symbol]
            if o.side == "SELL":
                broker.sell_all(o.symbol, float(bar["open"]), fx[inst.currency], iso, o.reason)
            elif o.symbol not in pf.positions and float(bar["open"]) > o.stop:
                broker.buy(o.symbol, o.qty, float(bar["open"]), inst.currency,
                           fx[inst.currency], o.stop, iso, o.reason)
        pf.pending = still_pending

        # 2. stops -----------------------------------------------------------
        for sym in list(pf.positions):
            bar = today.get(sym)
            if bar is None:
                continue
            pos = pf.positions[sym]
            if float(bar["low"]) <= pos.stop:
                fill = min(float(bar["open"]), pos.stop)
                broker.sell_all(sym, fill, fx[pos.currency], iso, "stop hit")

        # 2a. shares that have stopped trading (takeover, delisting, dead ticker) ----
        for sym in list(pf.positions):
            if sym in today:
                continue
            seen = pf.last_price_dates.get(sym) or pf.positions[sym].entry_date
            if (day - _d(seen)).days > STALE_DAYS:
                pos = pf.positions[sym]
                broker.sell_all(sym, pf.last_prices.get(sym, pos.avg_price), fx[pos.currency], iso,
                                f"no prices for {STALE_DAYS} days (delisted or taken over?)")

        # 2b. day-trading strategies go flat at the close --------------------
        if getattr(strategy, "intraday", False):
            for sym in list(pf.positions):
                if sym in today:
                    broker.sell_all(sym, float(today[sym]["close"]), fx[pf.positions[sym].currency],
                                    iso, "flat at close")

        # 3. mark to market --------------------------------------------------
        for sym, bar in today.items():
            pf.last_prices[sym] = float(bar["close"])
            if sym in pf.positions:
                pf.last_price_dates[sym] = iso
        for sym in [s for s in pf.last_price_dates if s not in pf.positions]:
            del pf.last_price_dates[sym]
        equity = pf.equity(fx)
        halted = use_halt and daily_loss_breached(pf.last_equity, equity, limits)
        equity_rows.append({
            "date": iso, "equity": round(equity, 2), "cash": round(pf.cash, 2),
            "positions_value": round(equity - pf.cash, 2),
            "n_positions": len(pf.positions), "halted": int(halted),
        })
        if monthly_deposit:
            # Only savings tests get this column; the daily state files keep their fixed layout.
            equity_rows[-1]["deposit"] = deposit

        # 4. signals for the next open ---------------------------------------
        queued = {o.symbol for o in pf.pending}
        decided_before = prev_full if monthly else prev_day
        can_decide = not monthly or day in full_days
        if not can_decide or (hasattr(strategy, "active")
                              and not strategy.active(day, decided_before, pf)):
            prev_day = day                      # nothing to decide today (e.g. mid-month)
            if can_decide:
                prev_full, pf.last_full_date = day, iso
            elif pf.last_full_date is None and prev_full:
                pf.last_full_date = prev_full.isoformat()
            pf.last_date, pf.last_equity = iso, equity
            continue
        hist = {s: bars[s].loc[:day] for s in today            # only symbols with a fresh bar
                if s in instruments and s not in queued}
        if tradable is not None:                # held positions are still managed and sold
            hist = {s: h for s, h in hist.items() if s in tradable or s in pf.positions}
        hist = {s: total_return_view(h) for s, h in hist.items()}   # dividend-adjusted signals
        n_universe = len(instruments) if tradable is None else len(tradable)
        def upto(series):
            return series[[d <= day for d in series.index]]
        seen = None if market is None else (
            {c: upto(m) for c, m in market.items()} if isinstance(market, dict) else upto(market))
        ctx = Context(day, decided_before, hist, pf, scores, n_universe, seen,
                      {s: i.currency for s, i in instruments.items()})
        candidates = []
        for sym, sig in strategy.signals(ctx).items():
            if sym not in hist:
                continue
            if sym in pf.positions:
                if sig.action == "SELL":
                    pf.pending.append(PendingOrder(sym, "SELL", pf.positions[sym].qty, iso,
                                                   reason=sig.reason))
                elif sig.stop > pf.positions[sym].stop:
                    pf.positions[sym].stop = round(sig.stop, 4)   # stops only move up
            elif sig.action == "BUY" and (tradable is None or sym in tradable):
                candidates.append((sig, sym, float(today[sym]["close"])))

        if not halted:
            open_risk = pf.open_risk(fx)
            n_open = len(pf.positions)
            cash = pf.cash
            for o in pf.pending:                # buys still waiting from an earlier day
                if o.side == "BUY" and o.symbol in pf.last_prices:
                    px, rate = pf.last_prices[o.symbol], fx[instruments[o.symbol].currency]
                    open_risk += max(px - o.stop, 0.0) * o.qty * rate if o.stop > 0 else 0.0
                    cash -= px * o.qty * rate
                    n_open += 1
            pot_scale = 1.0
            if getattr(strategy, "spend_all_cash", False):
                # The whole pot (cash incl. dividends + what today's sells will bring in) is
                # shared equally by the new buys, instead of a fixed share of equity each.
                selling = {o.symbol for o in pf.pending if o.side == "SELL"}
                pot = pf.cash + sum(pf.positions[s].qty * pf.last_prices.get(s, pf.positions[s].avg_price)
                                    * fx[pf.positions[s].currency] for s in selling if s in pf.positions)
                wanted = [(sig, sym, close) for sig, sym, close in candidates if sig.weight > 0]
                # A share costing more than its slice cannot be bought; give its slice to the rest.
                while wanted:
                    each = pot * 0.995 / len(wanted)
                    cheap = [w for w in wanted
                             if w[2] * fx[instruments[w[1]].currency] * 1.003 <= each]
                    if len(cheap) == len(wanted):
                        break
                    wanted = cheap
                keep = {sym for _, sym, _ in wanted}
                candidates = [c for c in candidates if c[0].weight <= 0 or c[1] in keep]
                if wanted:
                    planned = sum(equity * sig.weight for sig, _, _ in wanted)
                    pot_scale = pot * 0.995 / planned if planned > 0 else 1.0
            for sig, sym, close in sorted(candidates, key=lambda c: -c[0].score):
                rate = fx[instruments[sym].currency]
                if sig.weight > 0:
                    # weight-based models: cash is re-checked at the fill, after sells
                    qty = equity * sig.weight * pot_scale / (close * rate * 1.003)
                    qty = round(qty, 4) if getattr(strategy, "fractional", False) else int(qty)
                    if qty > 0:
                        pf.pending.append(PendingOrder(sym, "BUY", qty, iso, round(sig.stop, 4),
                                                       sig.reason))
                    continue
                size = size_position(
                    equity=equity, cash=cash, price=close, stop=sig.stop, fx=rate,
                    open_risk=open_risk, n_open=n_open, limits=limits,
                )
                if size.qty <= 0 or size.qty * close * rate < broker.costs.min_order_value:
                    continue                            # nothing, or too small to be worth the fee
                pf.pending.append(PendingOrder(sym, "BUY", size.qty, iso, round(sig.stop, 4),
                                               f"{sig.reason}; {size.reason}"))
                open_risk += (close - sig.stop) * size.qty * rate
                cash -= close * size.qty * rate
                n_open += 1

        prev_day = day
        if not ctx.deferred:
            prev_full, pf.last_full_date = day, iso
        elif pf.last_full_date is None and prev_full:
            pf.last_full_date = prev_full.isoformat()
        pf.last_date, pf.last_equity = iso, equity

    return equity_rows
