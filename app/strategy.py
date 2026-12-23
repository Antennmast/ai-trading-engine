"""Strategies turn completed bars into signals. No orders, no state, no I/O.

The "AI" plugs in through ScoreBook: any model (sentiment score, LLM, ML) only has
to write rows of symbol,date,score (-1..1) to signals/scores.csv. The engine never
lets a score bypass the risk limits.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date as Date
from typing import Optional

import pandas as pd


@dataclass(frozen=True)
class Signal:
    action: str                 # "BUY" | "SELL" | "HOLD"
    stop: float = 0.0           # proposed (trailing) stop, local currency; 0 = no stop
    score: float = 0.0          # ranking among BUY candidates
    reason: str = ""
    weight: float = 0.0         # >0: buy this share of equity instead of risk-based sizing


class ScoreBook:
    """External scores per symbol/date. Stale scores are ignored."""

    def __init__(self, rows: Optional[pd.DataFrame] = None, max_age_days: int = 5):
        self.max_age_days = max_age_days
        self._by_symbol: dict[str, pd.Series] = {}
        if rows is not None and len(rows):
            rows = rows.copy()
            rows["date"] = pd.to_datetime(rows["date"]).dt.date
            for sym, grp in rows.groupby("symbol"):
                self._by_symbol[str(sym)] = grp.sort_values("date").set_index("date")["score"]

    @classmethod
    def from_csv(cls, path, max_age_days: int = 5) -> "ScoreBook":
        try:
            return cls(pd.read_csv(path, dtype={"symbol": str}), max_age_days)
        except (FileNotFoundError, pd.errors.EmptyDataError):
            return cls(None, max_age_days)

    def get(self, symbol: str, asof: Date) -> Optional[float]:
        s = self._by_symbol.get(symbol)
        if s is None:
            return None
        s = s[[d <= asof for d in s.index]]       # never look into the future
        if s.empty or (asof - s.index[-1]).days > self.max_age_days:
            return None
        return float(s.iloc[-1])


def atr(bars: pd.DataFrame, n: int = 14) -> float:
    prev_close = bars["close"].shift(1)
    tr = pd.concat([
        bars["high"] - bars["low"],
        (bars["high"] - prev_close).abs(),
        (bars["low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    return float(tr.rolling(n).mean().iloc[-1])


@dataclass
class TrendStrategy:
    """Baseline swing rule: trade with the trend, ATR-based trailing stop.

    BUY  : close > SMA(fast) > SMA(slow)   (and score >= buy_score if a score exists)
    SELL : close < SMA(slow)               (or score <= sell_score)
    This is a placeholder to exercise the plumbing, not a validated edge.
    """
    fast: int = 20
    slow: int = 50
    atr_n: int = 14
    atr_mult: float = 2.5
    buy_score: float = 0.2
    sell_score: float = -0.5
    require_score: bool = False   # True: never buy without a fresh score

    intraday = False

    def signals(self, ctx: "Context") -> dict[str, Signal]:
        return {sym: self.decide(hist, ctx.pf.positions.get(sym), ctx.scores.get(sym, ctx.day))
                for sym, hist in ctx.hist.items()}

    def decide(self, bars: pd.DataFrame, has_position,
               score: Optional[float] = None) -> Signal:
        if len(bars) < self.slow + 1:
            return Signal("HOLD", reason="not enough history")
        close = float(bars["close"].iloc[-1])
        sma_f = float(bars["close"].rolling(self.fast).mean().iloc[-1])
        sma_s = float(bars["close"].rolling(self.slow).mean().iloc[-1])
        a = atr(bars, self.atr_n)
        if not a or a != a:                       # zero or NaN
            return Signal("HOLD", reason="no ATR")
        stop = close - self.atr_mult * a

        if has_position:
            if close < sma_s:
                return Signal("SELL", reason="close below slow SMA")
            if score is not None and score <= self.sell_score:
                return Signal("SELL", reason=f"score {score:+.2f}")
            return Signal("HOLD", stop=stop, reason="trail stop")

        if close > sma_f > sma_s:
            if score is None and self.require_score:
                return Signal("HOLD", reason="no fresh score")
            if score is not None and score < self.buy_score:
                return Signal("HOLD", reason=f"score {score:+.2f} too low")
            rank = (close / sma_s - 1.0) + (score or 0.0)
            why = "uptrend" + (f", score {score:+.2f}" if score is not None else "")
            return Signal("BUY", stop=stop, score=rank, reason=why)
        return Signal("HOLD", reason="no trend")


# ---------------------------------------------------------------------------
# Portfolio-level interface: every strategy implements signals(ctx).
# ---------------------------------------------------------------------------
@dataclass
class Context:
    day: Date
    prev_day: Optional[Date]            # previous bar date seen by the engine
    hist: dict                          # symbol -> bars up to and including `day`
    pf: object                          # Portfolio (read-only by convention)
    scores: ScoreBook
    universe_size: int = 0
    market: object = None               # index closes up to `day`: one Series, or {currency: Series}
    currency: dict = None               # symbol -> currency (home market)
    deferred: bool = False              # a monthly strategy sets this to try again the next day


def rsi(close: pd.Series, n: int = 2) -> float:
    delta = close.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    down = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    if down.iloc[-1] == 0:
        return 100.0
    return float(100 - 100 / (1 + up.iloc[-1] / down.iloc[-1]))


@dataclass
class BuyAndHold:
    """Benchmark: equal weight in every instrument, bought once, never sold.

    Uses fractional shares so that expensive shares are not left out of "the market", and
    reinvests each dividend in the share that paid it, like a total-return index.
    """
    intraday = False
    fractional = True
    reinvest_dividends = True

    def signals(self, ctx: Context) -> dict[str, Signal]:
        w = 1.0 / max(ctx.universe_size, 1)
        return {sym: Signal("BUY", weight=w, reason="benchmark equal weight")
                for sym in ctx.hist if sym not in ctx.pf.positions}


@dataclass
class MomentumRotation:
    """Hold the top_n instruments by past return; re-rank on the first bar of a month.

    Defaults follow the standard "12-1" definition from the literature: the return over
    the last 12 months, skipping the most recent month (which tends to reverse).
    """
    lookback: int = 252
    skip: int = 21
    top_n: int = 10
    spend_all_cash: bool = False     # True: new buys share the whole pot (cash + sells + dividends)
    intraday = False
    monthly = True                   # only decides on days when all home markets are open

    def active(self, day, prev_day, pf) -> bool:
        """Days on which signals() can return anything; lets the engine skip the rest."""
        new_month = prev_day is not None and prev_day.month != day.month
        return new_month or (not pf.positions and not pf.pending)

    def signals(self, ctx: Context) -> dict[str, Signal]:
        new_month = ctx.prev_day is not None and ctx.prev_day.month != ctx.day.month
        empty = not ctx.pf.positions and not ctx.pf.pending
        if not (new_month or empty):
            return {}
        ret = {s: float(h["close"].iloc[-1 - self.skip] / h["close"].iloc[-1 - self.lookback] - 1)
               for s, h in ctx.hist.items() if len(h) > self.lookback}
        winners = sorted(ret, key=ret.get, reverse=True)[: self.top_n]
        out = {s: Signal("SELL", reason="dropped out of top ranks")
               for s in ctx.pf.positions if s in ctx.hist and s not in winners}
        for s in winners:
            if s not in ctx.pf.positions:
                out[s] = Signal("BUY", weight=0.97 / self.top_n, score=ret[s],
                                reason=f"top {self.top_n} momentum 12-1 ({ret[s]:+.0%})")
        return out


@dataclass
class MomentumWithBrake(MomentumRotation):
    """Momentum 12-1 with a market brake per home market, checked at the monthly re-rank.

    Follows the trend-timing design in Faber (2007): each slice of the portfolio is either
    invested or in cash, independently, and the check is made once a month. The ten
    strongest shares are ranked exactly as in MomentumRotation. A winner whose home index
    (Oslo, Stockholm, Copenhagen, Helsinki) is below its 200-day average is not held: its
    tenth of the portfolio stays in cash and is NOT moved to other markets, because the
    purpose of the brake is to carry less risk when markets fall. A market reopens when its
    index is 1 % above the average (the gap avoids trading back and forth).
    """
    sma: int = 200
    band: float = 0.01

    def active(self, day, prev_day, pf) -> bool:
        # A fully braked portfolio is empty, but must still wait for the next month.
        return prev_day is None or prev_day.month != day.month

    def _state(self, series) -> tuple[bool, bool]:
        """(braked, clearly_above) for one index series."""
        if series is None or len(series) < self.sma:
            return False, True                          # no index data: no brake
        level, avg = float(series.iloc[-1]), float(series.tail(self.sma).mean())
        return level < avg, level >= avg * (1 + self.band)

    def signals(self, ctx: Context) -> dict[str, Signal]:
        if not self.active(ctx.day, ctx.prev_day, ctx.pf):
            return {}
        if ctx.market is None:
            return super().signals(ctx)
        ccy = ctx.currency or {}
        per_market = ctx.market if isinstance(ctx.market, dict) else None

        def state(sym):
            series = per_market.get(ccy.get(sym)) if per_market is not None else ctx.market
            return self._state(series)

        ret = {s: float(h["close"].iloc[-1 - self.skip] / h["close"].iloc[-1 - self.lookback] - 1)
               for s, h in ctx.hist.items() if len(h) > self.lookback}
        winners = sorted(ret, key=ret.get, reverse=True)[: self.top_n]
        out = {}
        for s in ctx.pf.positions:
            if s not in ctx.hist:
                continue
            if s not in winners:
                out[s] = Signal("SELL", reason="dropped out of top ranks")
            elif state(s)[0]:
                out[s] = Signal("SELL", reason="market brake: home index below 200-day average")
        for s in winners:
            braked, clearly_above = state(s)
            if s in ctx.pf.positions or braked or not clearly_above:
                continue                                # this slice stays in cash
            out[s] = Signal("BUY", weight=0.97 / self.top_n, score=ret[s],
                            reason=f"top {self.top_n} momentum 12-1 ({ret[s]:+.0%})")
        return out


@dataclass
class MomentumWithStop(MomentumRotation):
    """Momentum 12-1 with a stop-loss per share (Han, Zhou and Zhu, "Taming Momentum Crashes").

    At each monthly re-rank every holding gets a stop 10 % below that day's close. A share
    that falls through its stop is sold, and the money stays in cash until the next re-rank:
    no replacement is bought mid-month, as in the study. (The engine never lowers a stop,
    so a share kept from the month before keeps its old stop if that is higher.)
    """
    stop_pct: float = 0.10

    def active(self, day, prev_day, pf) -> bool:
        return prev_day is None or prev_day.month != day.month

    def signals(self, ctx: Context) -> dict[str, Signal]:
        new_month = ctx.prev_day is not None and ctx.prev_day.month != ctx.day.month
        first_run = ctx.prev_day is None
        if not (new_month or first_run):
            return {}                                   # stopped-out money waits for the re-rank
        ret = {s: float(h["close"].iloc[-1 - self.skip] / h["close"].iloc[-1 - self.lookback] - 1)
               for s, h in ctx.hist.items() if len(h) > self.lookback}
        winners = sorted(ret, key=ret.get, reverse=True)[: self.top_n]
        out = {s: Signal("SELL", reason="dropped out of top ranks")
               for s in ctx.pf.positions if s in ctx.hist and s not in winners}
        for s in winners:
            stop = round(float(ctx.hist[s]["close"].iloc[-1]) * (1 - self.stop_pct), 4)
            if s in ctx.pf.positions:
                out[s] = Signal("HOLD", stop=stop, reason="new month: stop reset")
            else:
                out[s] = Signal("BUY", weight=0.97 / self.top_n, stop=stop, score=ret[s],
                                reason=f"top {self.top_n} momentum 12-1 ({ret[s]:+.0%}), stop -{self.stop_pct:.0%}")
        return out


@dataclass
class MeanReversion:
    """Buy short, sharp dips in instruments that are in a longer uptrend."""
    trend: int = 100
    rsi_n: int = 2
    rsi_buy: float = 10.0
    exit_sma: int = 5
    max_days: int = 7
    atr_mult: float = 3.0
    intraday = False

    def signals(self, ctx: Context) -> dict[str, Signal]:
        out = {}
        for sym, h in ctx.hist.items():
            if len(h) < self.trend + 1:
                continue
            close = float(h["close"].iloc[-1])
            pos = ctx.pf.positions.get(sym)
            if pos:
                held = (ctx.day - Date.fromisoformat(pos.entry_date)).days
                if close > float(h["close"].rolling(self.exit_sma).mean().iloc[-1]):
                    out[sym] = Signal("SELL", reason="bounce: close above 5-day average")
                elif held >= self.max_days:
                    out[sym] = Signal("SELL", reason="time exit")
                continue
            r = rsi(h["close"], self.rsi_n)
            a = atr(h)
            if close > float(h["close"].rolling(self.trend).mean().iloc[-1]) and r < self.rsi_buy and a == a and a > 0:
                out[sym] = Signal("BUY", stop=close - self.atr_mult * a, score=-r,
                                  reason=f"dip in uptrend (RSI {r:.0f})")
        return out


@dataclass
class OpenToClose:
    """Day trading with daily bars: buy at the open, sell everything at the same close.

    Picks instruments in an uptrend with the strongest 5-day move. Exists mainly to
    measure what daily turnover costs.
    """
    top_n: int = 5
    fast: int = 20
    slow: int = 50
    intraday = True

    def signals(self, ctx: Context) -> dict[str, Signal]:
        cands = {}
        for sym, h in ctx.hist.items():
            if len(h) < self.slow + 1:
                continue
            c = h["close"]
            if float(c.iloc[-1]) > float(c.rolling(self.fast).mean().iloc[-1]) > float(c.rolling(self.slow).mean().iloc[-1]):
                cands[sym] = float(c.iloc[-1] / c.iloc[-6] - 1)
        picks = sorted(cands, key=cands.get, reverse=True)[: self.top_n]
        w = 0.95 / self.top_n
        return {s: Signal("BUY", weight=w, score=cands[s], reason="day trade: uptrend") for s in picks}


@dataclass
class ScoreRotation:
    """Hold the top_n instruments by external score; re-rank on the first bar of a month.

    This mirrors the strategy aksjescore's own backtest evaluates (top-ranked shares,
    equal weight, periodic rebalance), with fewer positions to suit a small account.
    """
    top_n: int = 10
    intraday = False
    monthly = True

    def signals(self, ctx: Context) -> dict[str, Signal]:
        new_month = ctx.prev_day is not None and ctx.prev_day.month != ctx.day.month
        empty = not ctx.pf.positions and not ctx.pf.pending
        if not (new_month or empty):
            return {}
        scored = {s: ctx.scores.get(s, ctx.day) for s in ctx.hist}
        scored = {s: v for s, v in scored.items() if v is not None}
        if len(scored) < self.top_n:            # no fresh scores: wait rather than guess
            ctx.deferred = True                 # and try again tomorrow, not next month
            return {}
        winners = sorted(scored, key=scored.get, reverse=True)[: self.top_n]
        out = {s: Signal("SELL", reason="dropped out of top scores")
               for s in ctx.pf.positions if s in ctx.hist and s not in winners}
        for s in winners:
            if s not in ctx.pf.positions:
                out[s] = Signal("BUY", weight=0.97 / self.top_n, score=scored[s],
                                reason=f"top {self.top_n} score ({50 + 50 * scored[s]:.0f})")
        return out


@dataclass
class EqualSlots:
    """The same signals as `base`, but with the money spread over `slots` equal positions.

    The risk-sized models hold four or five small positions and mostly cash, so their returns
    cannot be compared with models that are always invested. Here every buy gets the same
    share of the portfolio as in Momentum (0.97 / 10). Entry, exit and stop rules are unchanged.
    """
    base: object = field(default_factory=TrendStrategy)
    slots: int = 10
    intraday = False

    def signals(self, ctx: Context) -> dict[str, Signal]:
        sigs = self.base.signals(ctx)
        held = ctx.pf.positions
        leaving = {o.symbol for o in ctx.pf.pending if o.side == "SELL"}
        leaving |= {s for s, sig in sigs.items() if sig.action == "SELL" and s in held}
        waiting = sum(o.side == "BUY" for o in ctx.pf.pending)
        free = max(self.slots - len([s for s in held if s not in leaving]) - waiting, 0)
        buys = sorted((s for s, sig in sigs.items() if sig.action == "BUY" and s not in held),
                      key=lambda s: -sigs[s].score)[:free]
        out = {s: sig for s, sig in sigs.items() if sig.action != "BUY" or s in held}
        out.update({s: replace(sigs[s], weight=0.97 / self.slots) for s in buys})
        return out
